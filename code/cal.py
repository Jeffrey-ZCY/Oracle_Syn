import os
import glob
import re
import pandas as pd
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
parser = argparse.ArgumentParser(description='Generate the historical T/CX summary tables.')
parser.add_argument('--input-dir', type=Path, default=root / 'experiments')
parser.add_argument('--output-dir', type=Path, required=True)
parser.add_argument('--mode', choices=['normal', 'opt'], default='opt')
args = parser.parse_args()
input_folder = str(args.input_dir.resolve())
prefix = 'opt_' if args.mode == 'opt' else ''
file_pattern = os.path.join(input_folder, f'benchmark_{prefix}n*.csv')
output_dir = str(args.output_dir.resolve())

metrics = ['t', 'cx']
competitors = ['esop', 'mqt', 'qiskit']
baseline = 'limtdd'

os.makedirs(output_dir, exist_ok=True)

all_files = glob.glob(file_pattern)
all_files = [p for p in all_files if re.fullmatch(rf'benchmark_{prefix}n\d+\.csv', os.path.basename(p))]
all_files.sort(key=lambda x: int(re.search(r'n(\d+)', x).group(1)) if re.search(r'n(\d+)', x) else 0)

if not all_files:
    print(f"❌ 未找到匹配的文件: {file_pattern}")
else:
    # 辅助函数：专门处理严格的百分比格式化规则
    def format_percentage(count, total):
        if count == total:
            return "100%"
        elif count == 0:
            return "0%"
        else:
            return f"{(count / total * 100):.1f}%"

    # ==========================================
    # 2. 核心计算逻辑
    # ==========================================
    for metric in metrics:
        metric_summary_data = [] # 原有的比较统计数据
        metric_avg_data = []     # 新增的平均值数据
        
        for file in all_files:
            n_match = re.search(r'n(\d+)', file)
            if not n_match: continue
            n = int(n_match.group(1))
            
            # 先读取去除了 truth_table 的全量数据
            df = pd.read_csv(file, usecols=lambda x: x != 'truth_table')
            
            # 👇 新增逻辑：n=4 时随机抽取20000条；其他情况如果超过20000条则截取前20000条
            if n == 4 and len(df) > 20000:
                # random_state=42 保证每次运行随机抽样的结果一致，方便实验复现
                df = df.sample(n=20000, random_state=42)
            elif len(df) > 20000:
                df = df.head(20000)
                
            total_cases = len(df)
            
            if total_cases == 0:
                continue
            
            # ------------------------------------------
            # 新增功能：计算当前 n 下的门数量平均值
            # ------------------------------------------
            avg_row = {'n': n}
            # 对应图片中的表头映射
            methods_map = {'limtdd': 'DD', 'esop': 'ESOP', 'qiskit': 'Qiskit'}
            
            for orig_name, out_name in methods_map.items():
                col_name = f"{orig_name}_{metric}"
                if col_name in df.columns:
                    # 将 -1 替换为 NaN，这样 pandas 会在计算均值时自动忽略失败/超时的case
                    valid_data = df[col_name].replace(-1, np.nan)
                    avg_row[out_name] = valid_data.mean()
                else:
                    avg_row[out_name] = np.nan
                    
            metric_avg_data.append(avg_row)
            
            # ------------------------------------------
            # 原有功能：计算优/劣/平的百分比
            # ------------------------------------------
            row_data = {'n': n, '#cases': total_cases}
            base_col = f'{baseline}_{metric}'
            
            if base_col not in df.columns:
                continue
                
            for comp in competitors:
                comp_col = f'{comp}_{metric}'
                
                if comp_col in df.columns:
                    # 处理 -1 的情况，替换为正无穷
                    comp_data = df[comp_col].replace(-1, float('inf'))
                    base_data_for_comp = df[base_col].replace(-1, float('inf'))
                    
                    # 统计具体符合条件的 case 数量
                    count_lower = (base_data_for_comp < comp_data).sum()
                    count_same  = (base_data_for_comp == comp_data).sum()
                    count_higher = (base_data_for_comp > comp_data).sum()
                    
                    # 使用严格的格式化规则
                    row_data[f'{comp}_lower'] = format_percentage(count_lower, total_cases)
                    row_data[f'{comp}_same'] = format_percentage(count_same, total_cases)
                    row_data[f'{comp}_higher'] = format_percentage(count_higher, total_cases)
                else:
                    row_data[f'{comp}_lower'] = "-"
                    row_data[f'{comp}_same'] = "-"
                    row_data[f'{comp}_higher'] = "-"
                    
            metric_summary_data.append(row_data)
            
        # ==========================================
        # 3. 转换为 DataFrame 并导出 CSV
        # ==========================================
        
        # 导出原有的百分比统计表
        if metric_summary_data:
            summary_df = pd.DataFrame(metric_summary_data)
            
            cols = ['n', '#cases']
            for comp in competitors:
                cols.extend([f'{comp}_lower', f'{comp}_same', f'{comp}_higher'])
                
            cols = [c for c in cols if c in summary_df.columns]
            summary_df = summary_df[cols]
            
            save_path = os.path.join(output_dir, f'{prefix}comparison_results_{metric}.csv')
            summary_df.to_csv(save_path, index=False)
            print(f"✅ 成功生成 {metric.upper()} 门百分比对比表: {save_path}")

        # 导出新增的平均值统计表
        if metric_avg_data:
            avg_df = pd.DataFrame(metric_avg_data)
            # 严格按照图片中的列顺序
            avg_cols = ['n', 'DD', 'ESOP', 'Qiskit']
            avg_cols = [c for c in avg_cols if c in avg_df.columns]
            avg_df = avg_df[avg_cols]
            
            # 保留两位小数
            avg_df = avg_df.round(2)
            
            avg_save_path = os.path.join(output_dir, f'{prefix}average_{metric}_gate_count.csv')
            avg_df.to_csv(avg_save_path, index=False)
            print(f"📊 成功生成 {metric.upper()} 门平均值表: {avg_save_path}")

print("\n🎉 所有表格数据生成任务完成！")
