"""Benchmark LimTDD, ESOP, MQT and Qiskit, serially or with process workers."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import itertools
import multiprocessing
from pathlib import Path
import random
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent.parent
METHODS = ('limtdd', 'esop', 'mqt', 'qiskit')
FIELDS = ['truth_table'] + [m + '_' + k for m in METHODS for k in ('t', 'cx', 'd', 'time')]
sys.set_int_max_str_digits(100000)


def parse_args():
    parser = argparse.ArgumentParser(description='Oracle synthesis benchmark')
    parser.add_argument('--n', type=int, nargs='+', required=True, help='variable counts, e.g. --n 3 4 5')
    parser.add_argument('--limit', type=int, default=20000, help='total cases per n')
    parser.add_argument('--workers', type=int, default=1, help='1: serial; >1: multiprocessing')
    parser.add_argument('--optimize-order', action='store_true', help='try all variable orders')
    parser.add_argument('--sampling', choices=['random', 'first'], default='random')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--skip-qiskit', action='store_true')
    parser.add_argument('--skip-mqt', action='store_true')
    parser.add_argument('--no-lookup-table', action='store_true')
    parser.add_argument('--input-dir', type=Path, default=ROOT / 'data')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'experiments')
    parser.add_argument('--esop-exe', type=Path)
    parser.add_argument('--resume', action='store_true', help='skip cases already in the output CSV')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if args.limit < 1 or args.workers < 1 or any(n < 1 for n in args.n):
        parser.error('n, limit and workers must be positive')
    if len(set(args.n)) != len(args.n):
        parser.error('duplicate n values')
    return args


def read_completed(path):
    if not path.exists():
        return set()
    with path.open('rb') as f:
        f.seek(-1, 2)
        if f.read(1) != b'\n':
            raise ValueError(f'Incomplete final row: {path}')
    seen = set()
    with path.open(newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            raise ValueError(f'Unexpected CSV columns: {path}')
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f'Incomplete CSV row: {path}')
            tt = int(row['truth_table'])
            if tt in seen:
                raise ValueError(f'Duplicate truth table in {path}')
            seen.add(tt)
    return seen


def process_single_case(job):
    n, tt, optimize, lookup, skip_mqt, skip_qiskit, esop_exe = job
    row = {'truth_table': tt}
    errors = []
    for method in METHODS:
        row.update({method+'_t': -1, method+'_cx': -1, method+'_d': -1, method+'_time': 0.0})
        if (method == 'mqt' and skip_mqt) or (method == 'qiskit' and skip_qiskit):
            continue
        try:
            if method == 'limtdd':
                from TDD.Syn import get_TDD_from_truth_table
                from oracle_synthesis_engine import OracleSynthesizer
                synthesizer = OracleSynthesizer(n)
                orders = itertools.permutations(range(n)) if optimize else [tuple(reversed(range(n)))]
                best = None
                best_time = 0.0
                for permutation in orders:
                    order = [f'x{i}' for i in permutation]
                    start = time.perf_counter()
                    tdd, _ = get_TDD_from_truth_table(n, tt, order, add_neg=True)
                    circuit = synthesizer.synthesize(tdd)
                    metrics = synthesizer.evaluate_metrics(circuit, optimization_level=3,
                                                          use_lookup_table=lookup, truth_table_data=None)
                    elapsed = time.perf_counter() - start
                    if best is None or metrics['t_count'] < best['t_count']:
                        best = metrics
                        best_time = elapsed
                t, cx, depth, duration = best['t_count'], best['cx_count'], best['depth'], best_time
            elif method == 'esop':
                from esop_comparator import synthesize_with_esop_baseline
                t, cx, depth, duration = synthesize_with_esop_baseline(n, tt, lookup, exe_path=esop_exe)
            elif method == 'mqt':
                from mqt_comparator import synthesize_with_mqt
                t, cx, depth, duration = synthesize_with_mqt(n, tt, lookup)
            else:
                from qiskit_comparator import synthesize_with_qiskit_baseline
                t, cx, depth, duration = synthesize_with_qiskit_baseline(n, tt, lookup)
            row.update({method+'_t': t, method+'_cx': cx, method+'_d': depth, method+'_time': duration})
            if t < 0 or cx < 0:
                raise RuntimeError(f'{method} returned negative costs')
        except Exception:
            errors.append(f'n={n}, truth_table={tt}, method={method}\n{traceback.format_exc()}')
    return row, errors


def main():
    args = parse_args()
    plans = []
    for n in args.n:
        source = args.input_dir / f'exorcism_rand_tcost_{n}.txt'
        with source.open(encoding='utf-8') as f:
            ids = [int(line.split(':')[0]) for line in f if line.strip()]
        if len(set(ids)) != len(ids) or any(tt < 0 or tt.bit_length() > 2**n for tt in ids):
            raise ValueError(f'Invalid or duplicate truth table in {source}')
        path = args.output_dir / f'benchmark_{"opt_" if args.optimize_order else ""}n{n}.csv'
        if path.exists() and not args.resume:
            raise FileExistsError(f'{path} exists; use --resume to continue')
        done = read_completed(path) if args.resume else set()
        if not done.issubset(ids):
            raise ValueError(f'Output contains cases not found in {source}')
        if args.sampling == 'random':
            random.Random(args.seed).shuffle(ids)
        remaining = [tt for tt in ids if tt not in done][:max(0, args.limit - len(done))]
        plans.append((n, remaining, path, len(done)))
        print(f'n={n}: {len(done)} saved, {len(remaining)} to run -> {path}', flush=True)
    if args.dry_run:
        return 0
    from esop_comparator import find_esop_executable
    executable = str(find_esop_executable(args.esop_exe))
    import oracle_synthesis_engine
    if not args.skip_mqt:
        import mqt_comparator
    if not args.skip_qiskit:
        import qiskit_comparator
    args.output_dir.mkdir(parents=True, exist_ok=True)
    failures = 0
    pool = ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context('spawn')) if args.workers > 1 else None
    try:
        for n, ids, path, saved in plans:
            jobs = [(n, tt, args.optimize_order, not args.no_lookup_table, args.skip_mqt,
                     args.skip_qiskit, executable) for tt in ids]
            results = pool.map(process_single_case, jobs) if pool else map(process_single_case, jobs)
            new_file = not path.exists()
            with path.open('a', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=FIELDS)
                if new_file:
                    writer.writeheader()
                for i, (row, errors) in enumerate(results, saved + 1):
                    if errors:
                        with (args.output_dir / 'errors.log').open('a', encoding='utf-8') as log:
                            log.write('\n'.join(errors) + '\n')
                        failures += 1
                    writer.writerow(row)
                    f.flush()
                    print(f'n={n} [{i}/{saved + len(ids)}] ' + ('failed (see errors.log)' if errors else 'done'), flush=True)
    finally:
        if pool:
            pool.shutdown(wait=True, cancel_futures=True)
    print(f'Finished: {failures} failed cases. Results: {args.output_dir}')
    return 1 if failures else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, ImportError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        sys.exit(2)
