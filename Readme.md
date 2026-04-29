# DDoracle: 基于决策图的量子 Oracle 高效综合框架

DDoracle 是一个专为量子 Oracle 电路综合与性能评测设计的科研框架。本项目利用张量/决策图（Tensor/Decision Diagrams, TDD）技术，实现了将任意 $n$ 变量布尔函数（真值表）向优化量子电路的高效转换。

在容错量子计算（FTQC）背景下，T 门和 CX 门的资源开销极高。DDoracle 旨在通过图优化技术，在保证逻辑正确性的前提下，最小化电路的 T-count、CX-count 及物理深度。

## 1. 核心特性

* **双引擎综合策略**：
    * **Syn1 (No-Ancilla)**：不使用辅助比特的标准递归综合逻辑，通过完全控制条件实现 Oracle。
    * **Syn2 (Single-Ancilla)**：利用单个辅助比特作为工作寄存器（Algorithm 1），通过控制开关复用逻辑分支，显著降低复杂函数的门开销。
* **变量顺序寻优 (Variable Reordering)**：
    * 支持 $O(n!)$ 复杂度的全排列搜索，用于寻找能使 TDD 结构最简的变量进入顺序。
    * 针对 $n \le 5$ 的函数可提供极其逼近理论最优的下界。
* **严谨的代价评估体系**：
    * 解耦逻辑综合与物理编译过程。
    * 核心指标通过内置的查表法（Lookup Table）计算，确保 T 门和 CX 门的统计符合学术界极限优化标准，避免底层编译器随机噪声的干扰。
* **多维度自动化评测**：一键横向对比 LIMTDD 方案与 ESOP、MQT 及 Qiskit 在基准测试集上的表现。

## 2. 项目结构

```text
DDoracle/
├── benchmark_runner.py          # 评测流水线入口，支持自动遍历真值表并生成 CSV 报告
├── oracle_synthesis_engine.py   # 核心综合引擎，包含 TDD 构建、Syn1/Syn2 算法及计价逻辑
├── qiskit_comparator.py         # Qiskit 综合基准适配器
├── mqt_comparator.py            # MQT (Munich Quantum Toolkit) 基准测试适配器
├── esop_comparator.py           # ESOP 基准测试适配器（连接底层 C++ 引擎）
├── esop.cpp                     # ESOP 逻辑最小化底层 C++ 实现
├── generate_data.py             # 数据集生成脚本，用于生成真值表及 Baseline 理论最优开销
├── data/                        # 存储生成的标准测试集（如 exorcism_rand_tcost_n.txt）
└── experiments/                 # 自动保存 benchmark_n*.csv 实验结果
```



## 3. 环境准备

本项目需要 Python 3.8+ 环境，建议使用虚拟环境（如 Conda 或 venv）配置依赖。

### 3.1 安装 Python 依赖

Bash

```
pip install numpy pandas qiskit mqt.qmap mqt.core
```

### 3.2 配置 C++ 编译环境

ESOP 逻辑最小化模块需要调用底层的 C++ 代码。请确保您的系统已安装 GCC 或 Clang 编译器：

- **Linux (Ubuntu)**: `sudo apt install build-essential`
- **Windows**: 推荐安装 MinGW-w64 或 Visual Studio C++ 桌面开发工具。
- **macOS**: 运行 `xcode-select --install`

若框架未提供自动化构建脚本，请在使用前手动编译 `esop.cpp`：

Bash

```
g++ -O3 esop.cpp -o esop_engine
```

## 4. 使用说明

### 第一步：生成测试数据集

在运行评测流水线之前，首先需要使用 `generate_data.py` 生成目标规模（$n$ 变量）的真值表文件，并获取 ESOP 基准的极限优化答案：

Bash

```
python generate_data.py
```

> 运行结束后，对应维度的数据集将自动保存至 `data/` 目录中。

### 第二步：启动基准评测

运行主程序 `benchmark_runner.py` 对各综合方案进行自动化评测对比：

Bash

```
python benchmark_runner.py
```

**评测参数调整建议（请在 `benchmark_runner.py` 中修改）：**

- `USE_LOOKUP_TABLE`: 保持 `True` 以开启精确查表计价模式。
- `optimize_order`: 变量排列寻优开关。当 $n \le 5$ 时建议设为 `True` 以获取 TDD 的最优结构；当 $n > 5$ 时，因耗时呈阶乘级增长，强烈建议设为 `False`，使用默认变量顺序以保证测试可顺利完成。

## 5. 实验结果说明

程序运行完毕后，会在 `experiments/` 目录下输出如 `benchmark_n3.csv` 的结果报告，核心指标说明如下：

- `truth_table`: 测试函数的整型 ID（十进制表示）。
- `*_t`: 非 Clifford 门（T 门）消耗数量，是衡量容错开销的最重要指标。
- `*_cx`: CNOT 双比特门数量。
- `*_d`: 量子电路物理深度（基于统一的 `basis_gates` 编译后得出）。
- `*_time`: 算法生成逻辑电路的经典计算耗时（单位：秒）。

