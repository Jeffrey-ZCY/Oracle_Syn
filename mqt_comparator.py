import time
import re
from mqt import syrec
from qiskit import QuantumCircuit
from qiskit_comparator import evaluate_circuit

def synthesize_with_mqt(n_vars, truth_table_int, use_lookup_table=True):
    bin_str = bin(truth_table_int)[2:].zfill(2**n_vars)
    truth_table_vec = [int(b) for b in bin_str]
    
    if sum(truth_table_vec) == 0: return 0, 0, 0, 0
    if sum(truth_table_vec) == 2**n_vars: return 0, 0, 1, 0 
        
    anf = list(truth_table_vec)
    for i in range(n_vars):
        step = 1 << i
        for j in range(0, 1 << n_vars, step * 2):
            for k in range(step):
                anf[j + k + step] ^= anf[j + k]
                
    statements_list = []
    for i, val in enumerate(anf):
        if val == 1:
            if i == 0:
                statements_list.append("target ^= 1")
            else:
                vars_in_term = [f"x{n_vars - 1 - b}" for b in range(n_vars) if (i >> b) & 1]
                if len(vars_in_term) == 1:
                    statements_list.append(f"target ^= {vars_in_term[0]}")
                else:
                    term_expr = vars_in_term[0]
                    for v in vars_in_term[1:]:
                        term_expr = f"({term_expr} & {v})"
                    statements_list.append(f"target ^= {term_expr}")
                    
    in_ports = ", ".join([f"in x{i}(1)" for i in range(n_vars)])
    statements_str = " ;\n    ".join(statements_list)
    syrec_code = f"module oracle({in_ports}, inout target(1))\n    {statements_str}\n"
    
    try:
        t_start = time.perf_counter()
        prog = syrec.program()
        prog.read_from_string(syrec_code)
        qc_container = syrec.annotatable_quantum_computation()
        syrec.cost_aware_synthesis(qc_container, prog)
        syn_time = time.perf_counter() - t_start
        
        raw_qasm = qc_container.qasm2_str()
        clean_qasm = re.sub(r'\b_([a-zA-Z0-9_]*)', r'mqt_\1', raw_qasm)
        qiskit_qc = QuantumCircuit.from_qasm_str(clean_qasm)
        
        t, cx, d = evaluate_circuit(qiskit_qc, optimization_level=3, use_lookup_table=use_lookup_table)
        return t, cx, d, syn_time
    except:
        return -1, -1, -1, 0