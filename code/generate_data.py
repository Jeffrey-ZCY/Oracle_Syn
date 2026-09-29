import os
import random
import time
from tqdm import tqdm
import sys
from pathlib import Path

sys.set_int_max_str_digits(100000)  # 突破 4300 位的转换限制

def generate_realistic_test_data(n_vars, target_samples=1000, data_dir=Path(__file__).resolve().parent.parent / 'data'):
    if not os.path.exists(data_dir):
        os.makedirs(data_dir)
        
    filename = os.path.join(data_dir, f'exorcism_rand_tcost_{n_vars}.txt')
    space_size = 2**(2**n_vars)
    actual_samples = min(space_size, target_samples)
    
    # 严格对齐论文的两张查表数组
    t_cost_list = [0, 0, 7, 16, 24, 62, 80, 200, 216, 272, 392, 448, 504, 560, 616, 672, 728]
    cx_cost_list = [0, 1, 6, 14, 20, 52, 68, 172, 184, 232, 336, 384, 432, 480, 528, 576, 624]
    
    print(f"\n🚀 开始 n={n_vars} | 随机抽样 {actual_samples} 个 Case并计算 ANF 基准三指标。")
    tt_ints_set = set()
    while len(tt_ints_set) < actual_samples:
        tt_ints_set.add(random.randint(0, space_size - 1))
    tt_ints = list(tt_ints_set)
        
    with open(filename, 'w') as f:
        for tt_int in tqdm(tt_ints, desc=f"Generating n={n_vars} Baseline"):
            # === 开始极其纯粹的综合计时 ===
            t_start = time.perf_counter()
            
            # 1. 转换为二进制向量
            bin_str = bin(tt_int)[2:].zfill(2**n_vars)
            truth_table_vec = [int(b) for b in bin_str]
            
            # 2. 极速 ANF (代数正规型) 变换
            anf = list(truth_table_vec)
            for i in range(n_vars):
                step = 1 << i
                for j in range(0, 1 << n_vars, step * 2):
                    for k in range(step):
                        anf[j + k + step] ^= anf[j + k]
            
            # === 计时结束 (只计算法逻辑耗时，不计查表和IO耗时) ===
            syn_time = time.perf_counter() - t_start
            
            # 3. 根据 ANF 结果查表计算 T-Cost 和 CX-Cost
            baseline_t_cost = 0
            baseline_cx_cost = 0
            for i, val in enumerate(anf):
                if val == 1:
                    if i == 0:
                        ctrl_num = 0 # 只有一个 X 门
                    else:
                        ctrl_num = bin(i).count('1')
                        
                    if ctrl_num < len(t_cost_list):
                        baseline_t_cost += t_cost_list[ctrl_num]
                        baseline_cx_cost += cx_cost_list[ctrl_num]
                    else:
                        baseline_t_cost += t_cost_list[-1]
                        baseline_cx_cost += cx_cost_list[-1]
            
            # 4. 写入数据，格式: [整数]:[T代价],[CX代价],[时间]
            f.write(f"{tt_int}:{baseline_t_cost},{baseline_cx_cost},{syn_time:.6f}\n")

if __name__ == "__main__":
    print("=== ⚡ 启动ESOP基准数据生成器 ===")
    
    # 你可以在这里修改需要生成的变量维度和样本量
    for n_vars in range(2, 11):  # 从2变量到10变量
        generate_realistic_test_data(n_vars=n_vars, target_samples=80000)  # 每个维度生成40000个样本
    
    for n_vars in range(11, 18):  # 从11变量到12变量
        generate_realistic_test_data(n_vars=n_vars, target_samples=20000)  # 每个维度生成40000个样本
    
    print("\n✅ 数据生成完毕！")
