import numpy as np
from TDD.TDD import TDD, Ini_TDD,Clear_TDD,set_index_order,get_unique_table_num,set_root_of_unit,get_count,cont,renormalize,Slicing2,Slicing
from TDD.TDD_Q import cir_2_tn,get_real_qubit_num,add_trace_line,add_inputs,add_outputs,gen_cir
from TDD.TN import Index,Tensor,TensorNetwork
from TDD.Syn import *
import time
import random
from qiskit import QuantumCircuit, transpile
import warnings
import copy

warnings.simplefilter("ignore")


class OracleSynthesizer:
    def __init__(self, num_inputs):
        self.n = num_inputs
        self.t_cost_list = [0, 0, 7, 16, 24, 62, 80, 200, 216, 272, 392, 448, 504, 560, 616, 672, 728]
        self.cx_cost_list = [0, 1, 6, 14, 20, 52, 68, 172, 184, 232, 336, 384, 432, 480, 528, 576, 624]

    def synthesize(self, tdd):
        return oracle_syn2(tdd, n=self.n, n_r=self.n)

    def to_qiskit_circuit(self, custom_circuit):
        max_q = 0
        for g in custom_circuit.data:
            max_q = max(max_q, g.q_t)
            if g.q_c:
                max_q = max(max_q, max(g.q_c.keys()))
                
        qc = QuantumCircuit(max_q + 1)
        
        for g in custom_circuit.data:
            ctrl_qubits = list(g.q_c.keys())
            anti_ctrls = [q for q, val in g.q_c.items() if val == 0]
            for q in anti_ctrls: qc.x(q)
                
            if len(ctrl_qubits) == 0: qc.x(g.q_t)
            elif len(ctrl_qubits) == 1: qc.cx(ctrl_qubits[0], g.q_t)
            elif len(ctrl_qubits) == 2: qc.ccx(ctrl_qubits[0], ctrl_qubits[1], g.q_t)
            else: qc.mcx(ctrl_qubits, g.q_t)
                
            for q in anti_ctrls: qc.x(q)
        return qc

    def verify_circuit(self, custom_circuit, truth_table_data):
        """
        验证生成的电路逻辑是否与真值表一致。
        truth_table_data: 扁平化的真值表向量 (例如 np.array([0,1,0,0...]))
        """
        n = self.n
        # 遍历所有可能的输入组合 (2^n)
        for k in range(2**n):
            # 将索引转换为二进制字符串
            input_bin = format(k & ((1 << n) - 1), f'0{n}b')
            
            # 初始化状态字典
            # 输入比特: 0 到 n-1
            current_state = {n - 1 - q: int(input_bin[q]) for q in range(n)}
            # 辅助比特 (Ancilla) 初始化为 1
            current_state[n] = 1 
            # 目标比特 (Target) 初始化为 0
            current_state[n + 1] = 0 
            
            # 备份初始状态，用于检查输入比特是否被改动（Oracle 不应改动输入比特）
            initial_input_state = copy.copy(current_state)
            
            # 模拟执行电路中的每一个门
            for gate in custom_circuit.data:
                # 检查控制条件
                is_triggered = True
                for ctrl_q, val in gate.q_c.items():
                    if current_state.get(ctrl_q) != val:
                        is_triggered = False
                        break
                
                # 如果满足控制条件，翻转目标比特
                if is_triggered:
                    current_state[gate.q_t] = 1 - current_state[gate.q_t]
            
            # 验证 1: 检查输入比特和辅助比特是否被还原 (保证无副作用)
            for q in range(n + 1):
                if current_state[q] != initial_input_state[q]:
                    print(f"验证失败: 输入/辅助比特在输入 {input_bin} 时被改动")
                    return False
            
            # 验证 2: 检查目标比特是否匹配真值表数据
            if current_state[n + 1] != truth_table_data[k]:
                print(f"验证失败: 输入 {input_bin} 的输出不匹配。预期 {truth_table_data[k]}, 实际 {current_state[n+1]}")
                return False
                
        print("验证成功: 电路逻辑与真值表完全一致！")
        return True
    

    def evaluate_metrics(self, custom_circuit, optimization_level=3, use_lookup_table=True, truth_table_data=None):
        """
        理论查表拿 T 和 CX，物理编译拿 Depth
        """
        t_start = time.perf_counter()
        qc = self.to_qiskit_circuit(custom_circuit)
        
        t_count, cx_count = 0, 0
        
        if use_lookup_table:
            # 直接对原始 custom_circuit 查表，绝对不丢失信息
            for gate in custom_circuit.data:
                ctrl_num = len(gate.q_c.keys())
                if ctrl_num < len(self.t_cost_list):
                    t_count += self.t_cost_list[ctrl_num]
                    cx_count += self.cx_cost_list[ctrl_num]
                else:
                    t_count += self.t_cost_list[-1]
                    cx_count += self.cx_cost_list[-1]
        else:
            # 走统一计价器的编译模式
            from qiskit_comparator import evaluate_circuit
            t_count, cx_count, _ = evaluate_circuit(qc, optimization_level, use_lookup_table=False)

        if truth_table_data is not None:
            is_valid = self.verify_circuit(custom_circuit, truth_table_data)

        # 统一使用 Qiskit 测深度
        depth_basis = ['cx', 'u', 'p', 'h', 's', 'sdg', 't', 'tdg', 'x', 'y', 'z']
        transpiled_qc = transpile(qc, basis_gates=depth_basis, optimization_level=optimization_level)
        depth = transpiled_qc.depth()
        
        transpile_time = time.perf_counter() - t_start
        
        
        return {
            't_count': t_count,
            'cx_count': cx_count,
            'depth': depth,
            'transpile_time': transpile_time,
            'is_valid': is_valid if truth_table_data is not None else None
        }
    

def oracle_syn1(tdd, data_q=-1, n_r=0):
    """
    标准递归综合逻辑。
    逻辑说明：不使用辅助比特，通过完全控制条件实现 Oracle。
    """
    n = tdd.node.key + 1
    cir = Circuit(n + 1, [])
    if data_q == -1:
        data_q = n

    # 处理全局负号
    if tdd.neg:
        cir.data.append(Gate('x', {}, data_q))
        
    # 终端节点处理
    if tdd.node.key == -1:
        if abs(tdd.weight) < 1e-10:
            return Circuit(n_r + 1, [])
        else:
            cir.data.append(Gate('x', {}, data_q))
        return cir

    u = tdd.node

    # 分支处理逻辑
    if u.successor[0] != u.successor[1]:
        # 处理 0 分支
        bran_tdd_0 = get_branch_dd(u, 0)
        cir_end_t0 = oracle_syn1(bran_tdd_0, data_q)        
        cir_end_t0 = get_controlled_circuit2(cir_end_t0, {u.key: 0}, 1, True)
        cir.data += cir_end_t0.data
        
        # 处理 1 分支及算子映射
        reverse_q = []
        the_map = u.out_maps[1]
        while the_map.level > -1:
            reverse_q.append(the_map.level)
            the_map = the_map.father
            
        bran_tdd_1 = get_branch_dd(u, 1)
        cir_end_t1 = oracle_syn1(bran_tdd_1, data_q)
        cir_end_t1 = get_controlled_circuit2(cir_end_t1, {u.key: 1}, 1, True)
        
        # 应用映射翻转逻辑
        for g in cir_end_t1.data:
            for k in g.q_c:
                if k in reverse_q:
                    g.q_c[k] = 1 - g.q_c[k]
        cir.data += cir_end_t1.data
        
    else:       
        # 相同子节点（不分支）情况
        op_gates = []
        the_map = u.out_maps[1]
        while the_map.level > -1:
            g = Gate('x', {u.key: 1}, the_map.level)
            g.is_edge_op = True
            op_gates.append(g)
            the_map = the_map.father
        cir.data += op_gates

        bran_tdd = get_branch_dd(u, 0, False)
        cir_end_t0 = oracle_syn1(bran_tdd, data_q)
        
        if abs(u.out_weight[0]) > 1e-10:
            if u.out_negs[0]:
                target_cond = {u.key: 0} if abs(u.out_weight[1]) > 1e-10 else {}
                cir_end_t0.data = [Gate('x', target_cond, data_q)] + cir_end_t0.data
            if u.out_negs[1]:
                cir_end_t0.data = [Gate('x', {u.key: 1}, data_q)] + cir_end_t0.data
                    
            if abs(u.out_weight[1]) < 1e-10:
                cir_end_t0 = get_controlled_circuit2(cir_end_t0, {u.key: 0}, 1, True)
            cir.data += cir_end_t0.data
        
        op_gates.reverse()
        cir.data += op_gates

    # 映射恢复
    reverse_q = []
    the_map = tdd.map
    while the_map.level > -1:
        reverse_q.append(the_map.level)
        the_map = the_map.father 
    for g in cir.data:
        for k in g.q_c:
            if k in reverse_q:
                g.q_c[k] = 1 - g.q_c[k]
    
    return cir

def oracle_syn2(tdd, n=0, cond={}, data_q=-1, qa_used=False, n_r=0):
    """
    带单辅助比特的综合逻辑（Algorithm 1）。
    取自：Oracle_Syn2_v4.ipynb (Cell 7)
    """
    if n == 0:
        n = tdd.node.key + 1
    cir = Circuit(n + 2, [])
    qa = n
    data_q = n + 1
    
    # 终端情况
    if tdd.node.key == -1:
        if abs(tdd.weight) < 1e-10:
            return Circuit(n_r + 2, [])
        else:
            ctrl = {qa: 1} if qa_used else {}
            cir.data.append(Gate('x', ctrl, data_q))
        if tdd.neg:
            ctrl = {qa: 1} if qa_used else {}
            cir.data.append(Gate('x', ctrl, data_q))
        return cir
    
    # 混合策略：低层级切换至 syn1
    # 逻辑取自：run_data_v4.ipynb (Cell 2) 
    if tdd.node.key < n / 2 and n > 3:
        cir_t = oracle_syn1(tdd, data_q)
        cir_t = get_controlled_circuit2(cir_t, {qa: 1}, 1, True)
        return cir_t

    if tdd.neg:
        ctrl = {qa: 1} if qa_used else {}
        cir.data.append(Gate('x', ctrl, data_q))

    u = tdd.node

    # 分支节点处理：使用 qa 比特作为开关
    if u.successor[0] != u.successor[1]:
        qa_used = True
        # 关闭 1 分支
        cond_n = copy.copy(cond)
        cond_n[u.key] = 1
        g_close = Gate('x', cond_n, qa)
        g_close.is_edge_op = True
        cir.data.append(g_close)

        bran_tdd_0 = get_branch_dd(u, 0)
        cir_end_t0 = oracle_syn2(bran_tdd_0, n, cond | {u.key: 0}, data_q, qa_used)
        cir.data += cir_end_t0.data
    
        # 切换状态：关闭 0，打开 1
        g_toggle = Gate('x', cond, qa)
        g_toggle.is_edge_op = True
        cir.data.append(g_toggle)

        reverse_q = []
        the_map = u.out_maps[1]
        while the_map.level > -1:
            reverse_q.append(the_map.level)
            the_map = the_map.father
            
        bran_tdd_1 = get_branch_dd(u, 1)
        cir_end_t1 = oracle_syn2(bran_tdd_1, n, cond | {u.key: 1}, data_q, qa_used)
        for g in cir_end_t1.data:
            for k in g.q_c:
                if k in reverse_q:
                    g.q_c[k] = 1 - g.q_c[k]        
        cir.data += cir_end_t1.data

        # 恢复状态：打开 0
        cond_recover = copy.copy(cond)
        cond_recover[u.key] = 0
        g_recover = Gate('x', cond_recover, qa)
        g_recover.is_edge_op = True
        cir.data.append(g_recover)
    else:
        # 不分支节点处理
        op_gates = []
        the_map = u.out_maps[1]
        while the_map.level > -1:
            g = Gate('x', {u.key: 1}, the_map.level)
            g.is_edge_op = True
            op_gates.append(g)
            the_map = the_map.father
        cir.data += op_gates
        
        bran_tdd = get_branch_dd(u, 0, False)
        cir_end_t0 = oracle_syn2(bran_tdd, n, cond, data_q, qa_used)
        
        if abs(u.out_weight[0]) > 1e-10:
            if u.out_negs[0]:
                if qa_used:
                    t_cond = {qa: 1, u.key: 0} if abs(u.out_weight[1]) > 1e-10 else {qa: 1}
                else:
                    t_cond = {u.key: 0} if abs(u.out_weight[1]) > 1e-10 else {}
                cir_end_t0.data = [Gate('x', t_cond, data_q)] + cir_end_t0.data
            
            if u.out_negs[1]:
                t_cond = {qa: 1, u.key: 1} if qa_used else {u.key: 1}
                cir_end_t0.data = [Gate('x', t_cond, data_q)] + cir_end_t0.data
                    
            if abs(u.out_weight[1]) < 1e-10:
                cir_end_t0 = get_controlled_circuit2(cir_end_t0, {u.key: 0}, 1, True)
            cir.data += cir_end_t0.data
            
        op_gates.reverse()
        cir.data += op_gates
            
    # 映射恢复逻辑
    reverse_q = []
    the_map = tdd.map
    while the_map.level > -1:
        reverse_q.append(the_map.level)
        the_map = the_map.father 
    for g in cir.data:
        for k in g.q_c:
            if k in reverse_q:
                g.q_c[k] = 1 - g.q_c[k]
    return cir


if __name__ == "__main__":
    def run_test(num_vars, tt_index, label):
        print(f"\n--- 测试案例: {label} (n={num_vars}, index={tt_index}) ---")
        var_order = [f'x{i}' for i in range(num_vars)]
        tdd, data_vec = get_TDD_from_truth_table(num_vars, tt_index, var_order, add_neg=True)
        print(f"真值表向量: {data_vec.flatten()}")
        
        synthesizer = OracleSynthesizer(num_vars)
        result_circuit = synthesizer.synthesize(tdd)
        
        print(f"生成的门数量: {len(result_circuit.data)}")
        print(f"计算出的 T-cost: {synthesizer.calculate_t_cost(result_circuit)}")
        print("电路门序列:")
        for gate in result_circuit.data:
            print(gate)

    # 1. 简单的最小项测试 (您之前的用例)
    run_test(3, 16, "单最小项函数")

    # 2. 稍微复杂的函数 (例如包含多个 1 的真值表)
    # index 165 = 10100101 (二进制)
    run_test(3, 165, "复杂多路径函数")

    # 3. 较大规模的复杂函数
    run_test(5, 1234567, "5变量随机函数")