import os
import time
import csv
import itertools
import subprocess
from TDD.Syn import get_TDD_from_truth_table
from oracle_synthesis_engine import OracleSynthesizer
from qiskit_comparator import synthesize_with_qiskit_baseline
from mqt_comparator import synthesize_with_mqt
from esop_comparator import synthesize_with_esop_baseline
import sys
sys.set_int_max_str_digits(100000)  # 突破 4300 位的转换限制

# ==========================================
# 核心评测开关
# ==========================================
USE_LOOKUP_TABLE = True  # True: 查表法算门数， False: 开启纯 Qiskit 优化编译器
# ==========================================

def get_all_variable_orders(num_input):
    orders = []
    for order in list(itertools.permutations(range(num_input))):
        orders.append([f'x{i}' for i in order])
    return orders

def run_benchmark(n_vars, input_dir='data', output_dir='experiments', optimize_order=False, limit_n=None):
    input_num = n_vars
    file_path = os.path.join(input_dir, f'exorcism_rand_tcost_{input_num}.txt')
    
    if not os.path.exists(file_path):
        print(f"跳过: 找不到基准文件 {file_path}")
        return

    benchmark_data = {}
    with open(file_path, 'r') as f:
        for line in f:
            if not line.strip(): continue
            k, v = line.strip().split(':')
            
            # 【核心修复】：兼容解析新版的三指标格式 (T,CX,Time) 或老版的单指标格式 (T)
            if ',' in v:
                t_val, cx_val, time_val = v.split(',')
                # 将其存入字典（目前主流水线在测 LimTDD 等方案时暂时只用到键 k (tt_int)）
                benchmark_data[int(k)] = {
                    't': int(t_val), 
                    'cx': int(cx_val), 
                    'time': float(time_val)
                }
            else:
                benchmark_data[int(k)] = {'t': int(v)}
    
    space_size = 2**(2**input_num)
    max_cases = min(space_size, 20000)

    if limit_n is not None:
            # 如果指定了前 n 个，那就按指定数量截取（防超限保护）
            actual_limit = min(limit_n, len(benchmark_data))
            test_items = list(benchmark_data.items())[:actual_limit]
    else:
        # 否则按默认的全局限制来
        test_items = list(benchmark_data.items())[:max_cases]
        
    total = len(test_items)
    
    if total == 0: return


    our_results = []
    all_orders = get_all_variable_orders(input_num)
    test_orders = all_orders if optimize_order else all_orders[-1:]
    
    synthesizer = OracleSynthesizer(input_num)
    t_start = time.perf_counter()
    
    mode_str = "【查表模式】" if USE_LOOKUP_TABLE else "【Qiskit编译模式】"
    print(f"\n 开始四个方案的全指标评测 (n={input_num}) {mode_str} | 样本量: {total} | 测试数据量：{limit_n if limit_n is not None else '全量'}")

    for i, (tt_int, pre_calculated_vals) in enumerate(test_items):
        # 1. LimTDD
        best_case_metrics = None
        min_tcost = float('inf')
        lim_time_total = 0
        
        for order in test_orders:
            t_syn_start = time.perf_counter()
            tdd, data_vec = get_TDD_from_truth_table(input_num, tt_int, order, add_neg=True)
            circ = synthesizer.synthesize(tdd)
            syn_time = time.perf_counter() - t_syn_start
            
            metrics = synthesizer.evaluate_metrics(circ, optimization_level=3, use_lookup_table=USE_LOOKUP_TABLE, truth_table_data=None)
            if metrics['t_count'] < min_tcost:
                min_tcost = metrics['t_count']
                best_case_metrics = metrics
                lim_time_total = syn_time

        # 2. ESOP 
        esop_t, esop_cx, esop_d, esop_time = synthesize_with_esop_baseline(input_num, tt_int, USE_LOOKUP_TABLE)

        # 3. MQT 
        mqt_t, mqt_cx, mqt_d, mqt_time = synthesize_with_mqt(input_num, tt_int, USE_LOOKUP_TABLE)

        # 4. Qiskit 
        q_t, q_cx, q_d, q_time = synthesize_with_qiskit_baseline(input_num, tt_int, USE_LOOKUP_TABLE)

        our_results.append({
            'truth_table': tt_int,
            'limtdd_t': best_case_metrics['t_count'],
            'limtdd_cx': best_case_metrics['cx_count'],
            'limtdd_d': best_case_metrics['depth'],
            'limtdd_time': lim_time_total,
            'esop_t': esop_t,
            'esop_cx': esop_cx,
            'esop_d': esop_d,
            'esop_time': esop_time,
            'mqt_t': mqt_t,
            'mqt_cx': mqt_cx,
            'mqt_d': mqt_d,
            'mqt_time': mqt_time,
            'qiskit_t': q_t,
            'qiskit_cx': q_cx,
            'qiskit_d': q_d,
            'qiskit_time': q_time
        })
        
        if i % 100 == 0 and i > 0:
            print(f"  进度: {i}/{total} | 已耗时: {time.perf_counter() - t_start:.2f}s")

    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    out_path = os.path.join(output_dir, f'benchmark_n{input_num}.csv')
    fields = ['truth_table', 'limtdd_t', 'limtdd_cx', 'limtdd_d', 'limtdd_time',
              'esop_t', 'esop_cx', 'esop_d', 'esop_time',
              'mqt_t', 'mqt_cx', 'mqt_d', 'mqt_time',
              'qiskit_t', 'qiskit_cx', 'qiskit_d', 'qiskit_time']
    with open(out_path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(our_results)
    print(f"✅ n={input_num} 评测完毕！数据已保存至: {out_path}\n")

if __name__ == "__main__":
    for n in range(8, 12):
        run_benchmark(n_vars=n, input_dir='data', output_dir='experiments', optimize_order=False,limit_n=None)