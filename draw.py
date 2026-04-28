import os
import glob
import re
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

# ==========================================
# 1. 配置与初始化
# ==========================================
folder_path = 'experiments'  # CSV文件所在文件夹
metrics = ['t', 'cx', 'd', 'time']
schemes = ['limtdd', 'esop', 'mqt', 'qiskit']
competitors = ['esop', 'mqt', 'qiskit']

file_pattern = os.path.join(folder_path, 'benchmark_n*.csv')
all_files = glob.glob(file_pattern)
# 按文件名中的 n 排序
all_files.sort(key=lambda x: int(re.search(r'n(\d+)', x).group(1)) if re.search(r'n(\d+)', x) else 0)

lsh_summary_data = []

# ==========================================
# 2. 批量处理文件
# ==========================================
for file in all_files:
    n_match = re.search(r'n(\d+)', file)
    if not n_match: continue
    n = int(n_match.group(1))
    
    df = pd.read_csv(file)
    total_cases = len(df)
    
    # --- A. 计算 LSH 数据 (用于汇总 CSV) ---
    row_lsh = {'n': n}
    for m in metrics:
        base_col = f'limtdd_{m}'
        for comp in competitors:
            comp_col = f'{comp}_{m}'
            
            # 计算百分比
            lower = (df[base_col] < df[comp_col]).sum() / total_cases * 100
            same  = (df[base_col] == df[comp_col]).sum() / total_cases * 100
            higher = (df[base_col] > df[comp_col]).sum() / total_cases * 100
            
            # 命名格式: 方案_指标_高中低
            row_lsh[f'{comp}_{m}_lower'] = lower
            row_lsh[f'{comp}_{m}_same'] = same
            row_lsh[f'{comp}_{m}_higher'] = higher
            
    lsh_summary_data.append(row_lsh)

    # # --- B. 绘制分布图 (参考论文图7: 4x4 矩阵) ---
    # fig, axes = plt.subplots(4, 4, figsize=(20, 18))
    # fig.suptitle(f'Distribution of Quantum Circuit Metrics (n={n})', fontsize=22, y=1.02)
    
    # for i, scheme in enumerate(schemes):
    #     for j, m in enumerate(metrics):
    #         ax = axes[i, j]
    #         col_name = f'{scheme}_{m}'
            
    #         if col_name in df.columns:
    #             # 统计每个数值出现的百分比 (类似于图7的分布)
    #             counts = df[col_name].value_counts().sort_index()
    #             percents = (counts / total_cases) * 100
                
    #             # 绘图
    #             ax.bar(percents.index.astype(str), percents.values, 
    #                    color='#4C72B0', edgecolor='white', alpha=0.8)
                
    #             ax.set_title(f'{scheme.upper()} - {m.upper()}', fontsize=12)
    #             ax.set_ylabel('Functions (%)')
                
    #             # 优化坐标轴标签：如果数据点太多，只显示部分标签
    #             if len(percents) > 15:
    #                 for label in ax.get_xticklabels()[::2]: label.set_visible(False)
    #             plt.setp(ax.get_xticklabels(), rotation=45, fontsize=8)

    # plt.tight_layout()
    # plt.savefig(f'distribution_plots_n{n}.png', dpi=300, bbox_inches='tight')
    # plt.close()
    # print(f"已生成 n={n} 的 16 张分布对比图 (distribution_plots_n{n}.png)")

# ==========================================
# 3. 导出汇总 CSV
# ==========================================
lsh_df = pd.DataFrame(lsh_summary_data)
# 调整列顺序，确保 n 在第一列
cols = ['n'] + [c for c in lsh_df.columns if c != 'n']
lsh_df = lsh_df[cols]

lsh_df.to_csv('results/comparison_results.csv', index=False)
print("\n✅ 任务完成！")
print(f"1. 汇总数据已保存至: comparison_results.csv")
print(f"2. 每个 n 对应的 16 张指标分布图已保存在当前目录下。")