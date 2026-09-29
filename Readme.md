# LimTDD Oracle Synthesis

**基于 LimTDD 的量子 Oracle 综合与实验比较。**

[实验结果](oracle_synthesis.pdf) · [运行实验](#运行实验) · [结果图片](#汇总结果和图片) · [代码](code/) · [数据](data/)

量子 Oracle 将经典布尔函数嵌入可逆电路，使函数可以在量子叠加态上被调用。对于布尔函数 $f$，常见的 bit-flip Oracle 实现为：

$$
U_f\lvert x\rangle\lvert y\rangle = \lvert x\rangle\lvert y\oplus f(x)\rangle.
$$

本项目研究如何利用 **Local Invertible Map Tensor Decision Diagram（LimTDD）** 中的结构信息生成这类电路。程序从真值表构建 LimTDD，通过递归处理和单辅助位的分支控制完成综合，并与 ESOP、MQT 和 Qiskit 的实现比较。

仓库包含实验代码、输入真值表、逐例结果和绘图文件。主要比较 T 门数和 CX 门数，同时记录线路深度与综合耗时。实验结果汇总在 [oracle_synthesis.pdf](oracle_synthesis.pdf)。

| 方法 | 实现方式 |
|---|---|
| LimTDD | 基于决策图的 Oracle 综合，可枚举变量顺序以选择较小的 T-count |
| ESOP | 通过 easy C++ 库生成 ESOP 表达式并计算门代价 |
| MQT | 将 ANF 表达式转换为 SyReC 程序，调用 MQT SyReC 综合 |
| Qiskit | 使用布尔表达式和 `BitFlipOracleGate` 构建 Oracle |

主入口支持多个变量规模、单进程或多进程运行，以及中断后续跑。

## 项目结构

```text
Oracle_Syn/
├── oracle_synthesis.pdf        # 实验结果表
├── readme.md
├── code/                       # Python 和 C++ 源码
│   ├── benchmark_runner.py     # 主实验入口，支持单进程和多进程
│   ├── oracle_synthesis_engine.py
│   ├── TDD/                    # LimTDD 底层实现
│   ├── esop.cpp
│   ├── CMakeLists.txt
│   ├── esop_comparator.py
│   ├── mqt_comparator.py
│   ├── qiskit_comparator.py
│   ├── generate_data.py        # 真值表生成
│   ├── sample.py               # 抽样
│   ├── cal.py                  # 汇总结果
│   ├── draw.py                 # 绘图
│   └── notebooks/              # 实验 notebook
├── easy/                       # ESOP 使用的 C++ 库，已包含依赖
├── build/                      # C++ 编译输出
├── data/                       # 输入真值表，n=2…14
├── experiments/                # 每个函数的实验结果
├── sampled_data/               # 抽取后用于统计的数据
├── results/                    # 汇总表
├── Fig/                        # 实验结果图片
└── others/                     # 补充说明材料
```

主要流程是：读取 `data/` 中的真值表，分别调用四种综合方法，将结果写入 `experiments/`，再用 `cal.py` 和 `draw.py` 汇总、绘图。

## 运行环境与编译

需要 Python 3.11 或更新版本、CMake 和支持 C++17 的编译器。以下命令从项目根目录执行。

下载项目并安装 Python 依赖：

```bash
git clone https://github.com/Jeffrey-ZCY/Oracle_Syn.git
cd Oracle_Syn
python -m pip install numpy qiskit==2.2.3 sympy mqt.syrec==2.0.0 networkx graphviz ipython pandas matplotlib tqdm
```

本项目已在 Qiskit 2.2.3、MQT SyReC 2.0.0 环境下完成小规模运行检查。

ESOP 使用根目录的 `easy/`，只需编译到一个 `build/` 目录：

```powershell
cmake -S code -B build
cmake --build build --config Release --target ESOP
```

程序会自动查找 `build/ESOP.exe` 或 `build/Release/ESOP.exe` 等常见构建位置。



## 运行实验

通过 `code/benchmark_runner.py` 选择实验参数。首次运行可以先测试 n=2 的全部 16 个函数：

```powershell
python code/benchmark_runner.py --n 2 --limit 16 --output-dir experiments/check
```

结果保存在 `experiments/check/benchmark_n2.csv`。使用四个进程运行多个变量规模：

```powershell
python code/benchmark_runner.py --n 5 6 7 --limit 20000 --workers 4 --output-dir experiments/reproduce
```

开启变量顺序优化：

```powershell
python code/benchmark_runner.py --n 3 4 --limit 256 --workers 4 --optimize-order --sampling first --output-dir experiments/order
```

普通实验输出 `benchmark_n数字.csv`，变量顺序优化输出 `benchmark_opt_n数字.csv`。优化时会枚举 n! 种排列，按 T-count 选择结果。

| 参数 | 用法 |
|---|---|
| `--n 5 6 7` | 分别运行指定的变量规模 |
| `--limit 20000` | 每个规模最多保留 20,000 个函数的结果 |
| `--workers 4` | 使用四个进程；默认 1，即单进程 |
| `--optimize-order` | 枚举变量顺序 |
| `--sampling first` | 按文件顺序取样；默认随机取样，seed 为 42 |
| `--seed 42` | 设置选样随机种子 |
| `--skip-qiskit` / `--skip-mqt` | 跳过对应方法 |
| `--output-dir` | 指定结果目录；默认 `experiments/` |
| `--resume` | 跳过 CSV 中已有的函数，继续运行 |

续跑时使用相同的实验参数，加上 `--resume` 即可。已有 CSV 不会被直接覆盖。其他参数可通过 `python code/benchmark_runner.py --help` 查看。

CSV 包含 17 列：`truth_table` 是函数编号，其余为四种方法各自的 `_t`、`_cx`、`_d`、`_time`。T/CX 默认按 MCX 代价表计算，深度由 Qiskit 编译获得，时间单位为秒。LimTDD 优化模式记录所选排列的构图、综合和评估耗时。跳过或未返回的指标记为 -1；发生运行异常时另写 `errors.log`。

仓库中的真值表可以直接使用，无需先执行 `generate_data.py`。



## 汇总结果和图片

对上面的 n=2 实验生成汇总表和图片：

```powershell
python code/cal.py --mode normal --input-dir experiments/check --output-dir results/check
python code/draw.py --mode normal --input-dir experiments/check --output-dir Fig/check
```

表格写入 `results/check/`，图片写入 `Fig/check/n2/`。处理变量顺序优化结果时，把 `--mode normal` 改为 `--mode opt`，并指定对应的输入目录。

已经完成的汇总表在 `results/`，`opt_` 前缀表示变量顺序优化。图片在 `Fig/n2/` 到 `Fig/n13/`、`Fig/opt_n3/` 到 `Fig/opt_n7/`。例如 `esop_t_n5.png` 表示 n=5 时相对 ESOP 的 T 门减少量分布，`cx` 表示 CX 门。

`cal.py` 保留现有统计方式：n=4 超过 20,000 条时固定随机抽样，其余规模最多取前 20,000 条；均值忽略 -1，比较百分比将 -1 按正无穷处理。

下面是 n=5 时相对 ESOP 的 T 门减少量分布示例，其余比较图见 [Fig/](Fig/)：

![n=5 时 LimTDD 相对 ESOP 的 T 门减少量分布](Fig/n5/esop_t_n5.png)

## 第三方依赖

ESOP 部分使用仓库内的 [easy](easy/) 库，其许可证保留在 [easy/LICENSE](easy/LICENSE)。Python 部分使用 Qiskit 和 MQT SyReC 等工具，相关接口位于 `code/*_comparator.py`。
