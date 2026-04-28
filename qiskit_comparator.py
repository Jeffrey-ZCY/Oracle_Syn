import time
import sympy as sp
from sympy.logic import SOPform
from qiskit import transpile, QuantumCircuit
from qiskit.circuit.library import BitFlipOracleGate

# 原版 ipynb 的查表数组
T_COST_LIST = [0, 0, 7, 16, 24, 62, 80, 200, 216, 272, 392, 448, 504, 560, 616, 672, 728]
CX_COST_LIST = [0, 1, 6, 14, 20, 52, 68, 172, 184, 232, 336, 384, 432, 480, 528, 576, 624]

def evaluate_circuit(qc, optimization_level=3, use_lookup_table=True):
    """
    统一指标评估器：指标解耦策略
    """
    if qc is None:
        return -1, -1, -1
        
    t_count = 0
    cx_count = 0

    if use_lookup_table:
        # 1. 严格查表法计算 T 和 CX (理论下界)
        for instruction in qc.data:
            op_name = instruction.operation.name
            if op_name in ['barrier', 'measure']:
                continue
                
            # 计算控制位数量
            if op_name == 'x':
                ctrl_num = 0
            elif op_name == 'cx':
                ctrl_num = 1
            elif op_name == 'ccx':
                ctrl_num = 2
            else:
                # 兼容 mcx, c3x 等多控门
                ctrl_num = len(instruction.qubits) - 1
                
            if ctrl_num < len(T_COST_LIST):
                t_count += T_COST_LIST[ctrl_num]
                cx_count += CX_COST_LIST[ctrl_num]
            else:
                # 兜底：超出查表范围取最大值
                t_count += T_COST_LIST[-1]
                cx_count += CX_COST_LIST[-1]
    else:
        # 纯 Qiskit 编译法获取 T 和 CX
        extended_basis = ['ccx', 'cswap', 'cx', 'h', 's', 'sdg', 't', 'tdg', 'x', 'y', 'z', 'u', 'p']
        try:
            qc_stage1 = transpile(qc, basis_gates=extended_basis, optimization_level=optimization_level)
        except:
            qc_stage1 = qc
        strict_basis = ['cx', 'h', 's', 'sdg', 't', 'tdg', 'x', 'y', 'z']
        transpiled_qc = transpile(qc_stage1, basis_gates=strict_basis, optimization_level=optimization_level)
        gate_counts = transpiled_qc.count_ops()
        t_count = gate_counts.get('t', 0) + gate_counts.get('tdg', 0)
        cx_count = gate_counts.get('cx', 0)

    # 2. 无论是否查表，物理线路深度 (Depth) 必须由拓扑编译决定
    depth_basis = ['cx', 'u', 'p', 'h', 's', 'sdg', 't', 'tdg', 'x', 'y', 'z']
    transpiled_for_depth = transpile(qc, basis_gates=depth_basis, optimization_level=optimization_level)
    depth = transpiled_for_depth.depth()
    
    return t_count, cx_count, depth

def synthesize_with_qiskit_baseline(n_vars, truth_table_int, use_lookup_table=True):
    """
    Qiskit 原生 Oracle 综合流程
    """
    t_start = time.perf_counter()
    bin_str = bin(truth_table_int)[2:].zfill(2**n_vars)
    truth_table_vec = [int(b) for b in bin_str]
    
    variables = [sp.Symbol(f'x{i}') for i in range(n_vars)]
    minterms = [i for i, val in enumerate(truth_table_vec) if val == 1]
    
    qc = QuantumCircuit(n_vars + 1)
    
    if len(minterms) == 0:
        pass
    elif len(minterms) == 2**n_vars:
        qc.x(n_vars)
    else:
        # 1. 解析逻辑表达式
        expr = SOPform(variables, minterms)
        logic_expr = str(expr).replace('&', ' & ').replace('|', ' | ').replace('~', '~')
        
        # 2. 调用 Qiskit 内部引擎
        oracle = BitFlipOracleGate(logic_expr)
        qc.compose(oracle, inplace=True)
        qc = qc.decompose() # 展开为基础受控门

    syn_time = time.perf_counter() - t_start
    t, cx, d = evaluate_circuit(qc, optimization_level=3, use_lookup_table=use_lookup_table)
    return t, cx, d, syn_time