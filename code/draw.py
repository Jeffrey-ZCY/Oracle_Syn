import os
import glob
import re
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import argparse
from pathlib import Path
import sys

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

# ==========================================
# 1. 配置与初始化
# ==========================================
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description='Plot the historical T/CX reduction distributions.')
parser.add_argument('--input-dir', type=Path, default=root / 'experiments')
parser.add_argument('--output-dir', type=Path, required=True)
parser.add_argument('--mode', choices=['normal', 'opt'], default='opt')
args = parser.parse_args()
folder_path = str(args.input_dir.resolve())
output_base_folder = str(args.output_dir.resolve())
os.makedirs(output_base_folder, exist_ok=True)
prefix = 'opt_' if args.mode == 'opt' else ''
metrics = ['t', 'cx', 'd', 'time']
schemes = ['limtdd', 'esop', 'mqt', 'qiskit']
competitors = ['esop', 'mqt', 'qiskit']

file_pattern = os.path.join(folder_path, f'benchmark_{prefix}n*.csv')
all_files = glob.glob(file_pattern)
all_files = [p for p in all_files if re.fullmatch(rf'benchmark_{prefix}n\d+\.csv', os.path.basename(p))]
if not all_files:
    parser.error(f'No benchmark CSV files found in {folder_path}')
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
    
    df = pd.read_csv(file, usecols=lambda x: x != 'truth_table')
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

# ==========================================
# 3. 导出汇总 CSV
# ==========================================
lsh_df = pd.DataFrame(lsh_summary_data)
# 调整列顺序，确保 n 在第一列
cols = ['n'] + [c for c in lsh_df.columns if c != 'n']
lsh_df = lsh_df[cols]

lsh_df.to_csv(os.path.join(output_base_folder, 'comparison_results.csv'), index=False)
print("\n 任务完成")
print(f"汇总数据已保存至: comparison_results.csv")





import os
import glob
import re
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import warnings

# ==========================================
# 0. 字体配置 (精准隔离策略)
# ==========================================
warnings.filterwarnings("ignore", category=UserWarning, module="matplotlib")

# 1. 全局字体严格锁定为 Times New Roman
plt.rcParams['font.family'] = 'serif'
plt.rcParams['font.serif'] = ['Times New Roman'] 
plt.rcParams['axes.unicode_minus'] = False  
plt.rcParams['mathtext.fontset'] = 'stix'

# ==========================================
# 1. 基础配置
# ==========================================
input_folder = folder_path

metrics = ['t', 'cx']            
competitors = ['esop', 'mqt', 'qiskit']  
baseline = 'limtdd'

# ==========================================
# 2. 核心绘图函数
# ==========================================
def plot_histogram(df, n, metric, comp, save_dir):
    base_col = f'{baseline}_{metric}'
    comp_col = f'{comp}_{metric}'
    
    if base_col not in df.columns or comp_col not in df.columns:
        return False

    reduction = df[comp_col] - df[base_col]
    counts = reduction.value_counts().sort_index()
    
    if counts.empty:
        return False

    fig, ax = plt.subplots(figsize=(12, 6))
    labels_added = {'< 0': False, '== 0': False, '> 0': False}

    for x_val, count in counts.items():
        if x_val < 0:
            color = '#C44E52'
            label = 'LimTDD Worse (< 0)' if not labels_added['< 0'] else ""
            labels_added['< 0'] = True
        elif x_val == 0:
            color = '#7F7F7F'
            label = 'Same (0)' if not labels_added['== 0'] else ""
            labels_added['== 0'] = True
        else:
            color = '#55A868'
            label = 'LimTDD Better (> 0)' if not labels_added['> 0'] else ""
            labels_added['> 0'] = True
            
        ax.bar(x_val, count, width=1.0, color=color, edgecolor='black', linewidth=0.2, label=label if label else "")

    min_val = counts.index.min()
    max_val = counts.index.max()

    # =========================================================
    # 【新增功能】：自适应计算最佳刻度步长 (Nice Step Algorithm)
    # =========================================================
    data_range = max_val - min_val
    if data_range <= 0:
        STEP = 10
    else:
        # 期望横坐标大概有 8 个左右的刻度
        rough_step = data_range / 8.0  
        # 计算数量级 (例如 15 -> 10, 150 -> 100)
        magnitude = 10 ** np.floor(np.log10(rough_step))
        # 归一化步长
        norm_step = rough_step / magnitude
        
        # 将步长吸附到最接近的 1, 2, 5, 10 这几个"优雅数字"上
        if norm_step < 1.5:
            nice_norm = 1
        elif norm_step < 3.5:
            nice_norm = 2
        elif norm_step < 7.5:
            nice_norm = 5
        else:
            nice_norm = 10
            
        STEP = int(nice_norm * magnitude)
        STEP = max(1, STEP)  # 保证步长最小为 1 (整数门)
    # =========================================================

    start_tick = int(np.floor(min_val / STEP) * STEP)
    end_tick = int(np.ceil(max_val / STEP) * STEP)

    xticks = np.arange(start_tick, end_tick + STEP, STEP)
    ax.set_xticks(xticks)
    ax.set_xticklabels([str(val) for val in xticks], fontsize=11)

    rightmost_x = max_val
    rightmost_y = counts[rightmost_x]
    y_offset = ax.get_ylim()[1] * 0.03 
    ax.text(rightmost_x, rightmost_y + y_offset, '*', 
            color='red', fontsize=20, fontweight='bold', ha='center', va='center')

    metric_upper = metric.upper()
    comp_upper = comp.upper()
    
    better_c = (reduction > 0).sum()
    same_c = (reduction == 0).sum()
    worse_c = (reduction < 0).sum()
    avg_red = reduction.mean()
    
    total_comp = df[comp_col].sum()
    total_base = df[base_col].sum()
    pct_red = (total_comp - total_base) / total_comp * 100 if total_comp > 0 else 0.0

    stats_text = (
        f"Benchmark n={n}: {metric_upper}-Count 优化统计\n"
        f"----------------------------------------\n"
        f"[>] LimTDD 更好 ({metric_upper}门减少) : {better_c} cases\n"
        f"[=] 表现相同    ({metric_upper}门相等) : {same_c} cases\n"
        f"[<] LimTDD 更差 ({metric_upper}门增加) : {worse_c} cases\n"
        f"----------------------------------------\n"
        f"平均 {metric_upper} 门减少量: {avg_red:.2f} / case\n"
        f"总体 {metric_upper} 门减少比例: {pct_red:.2f}% (基准: {comp_upper})"
    )

    props = dict(boxstyle='round,pad=0.6', facecolor='#F8F9FA', edgecolor='#D3D3D3', alpha=0.9)
    
    ax.text(0.98, 0.78, stats_text, transform=ax.transAxes, fontsize=10,
            verticalalignment='top', horizontalalignment='right', bbox=props,
            fontfamily=['SimSun', 'Microsoft YaHei', 'SimHei'])

    ax.set_xlabel(f'Reduced {metric_upper} Count ({comp_upper} - LimTDD)', fontsize=13)
    ax.set_ylabel('Case Number', fontsize=13)
    ax.set_title(f'Distribution of Reduced {metric_upper} Count ($n={n}$)', fontsize=15)

    ax.legend(loc='upper right', fontsize=11)
    ax.grid(axis='y', linestyle='--', alpha=0.6)
    
    # 动态计算左右留白边距 (大约留出 1/4 个刻度的宽度，最小为 2)
    pad = max(2, STEP // 4)
    ax.set_xlim(start_tick - pad, end_tick + pad)

    plt.tight_layout()
    
    os.makedirs(save_dir, exist_ok=True)
    save_path = os.path.join(save_dir, f'{comp}_{metric}_n{n}.png')
    plt.savefig(save_path, dpi=300)
    plt.close()
    
    return True

# ==========================================
# 3. 批量执行的主流程
# ==========================================
file_pattern = os.path.join(input_folder, f'benchmark_{prefix}n*.csv')
all_files = glob.glob(file_pattern)
all_files = [p for p in all_files if re.fullmatch(rf'benchmark_{prefix}n\d+\.csv', os.path.basename(p))]
all_files.sort(key=lambda x: int(re.search(r'n(\d+)', x).group(1)) if re.search(r'n(\d+)', x) else 0)

if not all_files:
    print(f"❌ 在 {input_folder} 文件夹下没有找到 benchmark_opt_n*.csv 文件！")
else:
    for file_path in all_files:
        n_match = re.search(r'n(\d+)', file_path)
        if not n_match: continue
        n = int(n_match.group(1))
        
        save_dir = os.path.join(output_base_folder, f'{prefix}n{n}')
        print(f"\n📂 开始处理 {file_path} (n={n}) ...")
        
        df = pd.read_csv(file_path, usecols=lambda x: x != 'truth_table')
        success_count = 0
        
        for metric in metrics:
            for comp in competitors:
                success = plot_histogram(df, n, metric, comp, save_dir)
                if success:
                    print(f"   [+] 成功生成: {save_dir}/{comp}_{metric}_n{n}.png")
                    success_count += 1
                    
        print(f"✅ n={n} 处理完成，共生成 {success_count} 张图表。")

print("\n🎉 全部批量自适应绘图任务执行完毕！")
