import os
import glob
import re
import pandas as pd
import argparse
from pathlib import Path
import sys

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

# ==========================================
# 1. 配置与初始化
# ==========================================
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description='Extract the historical 20,000-case subsets.')
parser.add_argument('--input-dir', type=Path, default=root / 'experiments')
parser.add_argument('--output-dir', type=Path, required=True)
args = parser.parse_args()
input_folder = str(args.input_dir.resolve())
file_pattern = os.path.join(input_folder, 'benchmark_n*.csv')  
output_dir = str(args.output_dir.resolve())

os.makedirs(output_dir, exist_ok=True)

all_files = glob.glob(file_pattern)
all_files = [p for p in all_files if re.fullmatch(r'benchmark_n\d+\.csv', os.path.basename(p))]
all_files.sort(key=lambda x: int(re.search(r'n(\d+)', x).group(1)) if re.search(r'n(\d+)', x) else 0)

if not all_files:
    print(f"❌ 未找到匹配的文件: {file_pattern}")
else:
    print(f"📂 开始提取并保存参与统计的数据 (100%保持原始文本格式，目标文件夹: {output_dir}/)...")
    
    # ==========================================
    # 2. 提取与保存逻辑
    # ==========================================
    for file in all_files:
        n_match = re.search(r'n(\d+)', file)
        if not n_match: continue
        n = int(n_match.group(1))
        
        # 👇 核心修改点：直接强转 dtype=str，将整张表作为原始文本读取
        # 这样可以避免 Pandas 解析浮点数导致的末尾去零或精度位数变动，确保数据完全一致
        df = pd.read_csv(file, dtype=str)
        
        original_len = len(df)
        
        # 应用与统计时完全相同的筛选逻辑
        if n == 4 and len(df) > 20000:
            df = df.sample(n=20000, random_state=42)
            action = "随机抽取 20000 条"
        elif len(df) > 20000:
            df = df.head(20000)
            action = "截取前 20000 条"
        else:
            action = f"保留全部 {original_len} 条 (不足20000)"
            
        if len(df) == 0:
            print(f"⚠️ 文件 {file} 为空，已跳过。")
            continue
            
        # 保存为新的 CSV 文件
        save_path = os.path.join(output_dir, f'benchmark_n{n}.csv')
        df.to_csv(save_path, index=False)
        
        print(f"✅ n={n:<2} | 原数据: {original_len:<6} -> 处理: {action:<18} | 已保存至: {save_path}")

print("\n🎉 所有数据提取完成！新生成的文件与原文件在文本、时间位数、真值表格式上已完全一致。")
