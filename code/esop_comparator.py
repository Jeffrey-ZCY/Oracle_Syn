# import time
# from qiskit import QuantumCircuit
# from qiskit_comparator import evaluate_circuit

# def synthesize_with_esop_baseline(n_vars, truth_table_int, use_lookup_table=True):
#     t_start = time.perf_counter()
#     bin_str = bin(truth_table_int)[2:].zfill(2**n_vars)
#     truth_table_vec = [int(b) for b in bin_str]
    
#     anf = list(truth_table_vec)
#     for i in range(n_vars):
#         step = 1 << i
#         for j in range(0, 1 << n_vars, step * 2):
#             for k in range(step):
#                 anf[j + k + step] ^= anf[j + k]
    
#     qc = QuantumCircuit(n_vars + 1)
#     for i, val in enumerate(anf):
#         if val == 1:
#             if i == 0:
#                 qc.x(n_vars)
#             else:
#                 ctrls = [b for b in range(n_vars) if (i >> (n_vars - 1 - b)) & 1]
#                 qc.mcx(ctrls, n_vars)
                
#     syn_time = time.perf_counter() - t_start
#     t, cx, d = evaluate_circuit(qc, optimization_level=3, use_lookup_table=use_lookup_table)
#     return t, cx, d, syn_time


import time
import os
import subprocess
from pathlib import Path


def find_esop_executable(exe_path=None):
    root = Path(__file__).resolve().parent.parent
    candidates = [Path(exe_path).resolve()] if exe_path is not None else [
        root / 'build' / 'Release' / 'ESOP.exe',
        root / 'build' / 'Debug' / 'ESOP.exe',
        root / 'build' / 'ESOP.exe',
        root / 'build' / 'ESOP',
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError('ESOP executable not found; build code/CMakeLists.txt or pass --esop-exe')

def synthesize_with_esop_baseline(n_vars, truth_table_int, use_lookup_table=True, exe_path=None):
    expected_hex_len = max(1, 2**(n_vars - 2)) 
    hex_str = hex(truth_table_int)[2:].zfill(expected_hex_len)
    
    exe_path = str(find_esop_executable(exe_path))
            
    t_count = -1
    cx_count = -1
    syn_time = 0.0
    
    try:
        result = subprocess.run(
            [exe_path, str(n_vars), hex_str], 
            capture_output=True, 
            text=True
        )
        
        output = result.stdout.strip()
        # 解析返回的 "T,CX,Time"
        if output and output.count(",") == 2:
            t_str, cx_str, time_str = output.split(",")
            t_count = int(t_str)
            cx_count = int(cx_str)
            syn_time = float(time_str)
    except Exception as e:
        pass
        
    # 物理深度必须交由物理编译器测定，此处保持 -1
    depth = -1
    
    return t_count, cx_count, depth, syn_time
