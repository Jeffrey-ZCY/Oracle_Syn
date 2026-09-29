"""Integration tests for the consolidated runner; all outputs use temp folders."""
import csv
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / 'code' / 'benchmark_runner.py'


class RunnerTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(RUNNER), *map(str, args)],
                              cwd=tempfile.gettempdir(), capture_output=True, text=True,
                              encoding='utf-8', timeout=120)

    def assert_ok(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def read_rows(self, folder, name='benchmark_n2.csv'):
        with (Path(folder) / name).open(newline='', encoding='utf-8') as f:
            return list(csv.DictReader(f))

    def test_help_and_dry_run_do_not_need_working_directory_or_create_outputs(self):
        self.assert_ok(self.run_cli('--help'))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'new'
            self.assert_ok(self.run_cli('--n', 2, 3, '--limit', 2, '--output-dir', out, '--dry-run'))
            self.assertFalse(out.exists())

    def test_serial_parallel_preserve_ids_and_gate_counts_and_resume_without_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/'serial', Path(tmp)/'parallel'
            self.assert_ok(self.run_cli('--n', 2, '--limit', 16, '--output-dir', a))
            self.assert_ok(self.run_cli('--n', 2, '--limit', 16, '--workers', 2, '--output-dir', b))
            one, two = self.read_rows(a), self.read_rows(b)
            self.assertEqual({int(r['truth_table']) for r in one}, set(range(16)))
            cols = [m+s for m in ['limtdd','esop','mqt','qiskit'] for s in ['_t','_cx']]
            extract = lambda rs: {r['truth_table']:tuple(r[c] for c in cols) for r in rs}
            self.assertEqual(extract(one), extract(two))
            self.assertEqual(len(one[0]),17)
            self.assertEqual([p.name for p in a.iterdir()],['benchmark_n2.csv'])
            for r in one:
                self.assertTrue(all(int(r[m+'_t'])>=0 for m in ['limtdd','esop','mqt','qiskit']))
            before = (a/'benchmark_n2.csv').read_bytes()
            self.assertNotEqual(self.run_cli('--n', 2, '--limit', 16, '--output-dir', a).returncode, 0)
            self.assertEqual(before, (a/'benchmark_n2.csv').read_bytes())
            # Simulate interruption after a complete row, then resume with a different worker count.
            with (a/'benchmark_n2.csv').open('w',newline='',encoding='utf-8') as f:
                w=csv.DictWriter(f,fieldnames=list(one[0]));w.writeheader();w.writerows(one[:3])
            self.assert_ok(self.run_cli('--n', 2, '--limit', 16, '--workers', 2, '--output-dir', a, '--resume'))
            resumed=self.read_rows(a)
            self.assertEqual(len(resumed), 16)
            self.assertEqual(extract(one),extract(resumed))

    def test_optimized_costs_match_pre_move_baseline_and_skips_are_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp)/'data';data.mkdir()
            (data/'exorcism_rand_tcost_3.txt').write_text('16:16,14,0\n')
            out=Path(tmp)/'run'
            self.assert_ok(self.run_cli('--n',3,'--limit',1,'--input-dir',data,'--output-dir',out,'--optimize-order'))
            r=self.read_rows(out,'benchmark_opt_n3.csv')[0]
            self.assertEqual([int(r[c]) for c in ['limtdd_t','limtdd_cx','esop_t','esop_cx','mqt_t','mqt_cx','qiskit_t','qiskit_cx']],
                             [16,14,16,14,21,20,16,14])
            skipped=Path(tmp)/'skip'
            self.assert_ok(self.run_cli('--n',3,'--limit',1,'--input-dir',data,'--output-dir',skipped,'--skip-qiskit','--skip-mqt'))
            r=self.read_rows(skipped,'benchmark_n3.csv')[0]
            self.assertEqual((r['qiskit_t'],r['mqt_t']),('-1','-1'))

    def test_resume_rejects_duplicate_rows_and_malformed_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'run'
            args=['--n',2,'--limit',2,'--output-dir',out,'--skip-mqt','--skip-qiskit']
            self.assert_ok(self.run_cli(*args))
            p=out/'benchmark_n2.csv';original=p.read_bytes()
            with p.open('a',encoding='utf-8') as f:f.write(original.decode().splitlines()[1]+'\n')
            self.assertNotEqual(self.run_cli(*args,'--resume').returncode,0)
            p.write_bytes(original+b'incomplete,row\n')
            self.assertNotEqual(self.run_cli(*args,'--resume').returncode,0)
            p.write_bytes(original.rstrip(b'\r\n'))
            self.assertNotEqual(self.run_cli(*args,'--resume').returncode,0)

    def test_missing_dependency_result_is_not_reported_as_success(self):
        # A missing explicitly selected ESOP executable must fail before creating a result directory.
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'run'
            r=self.run_cli('--n',2,'--limit',1,'--output-dir',out,'--esop-exe',Path(tmp)/'absent.exe')
            self.assertNotEqual(r.returncode,0)
            self.assertFalse(out.exists())

    def test_postprocessors_use_requested_run_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'source';source.mkdir()
            fields=['truth_table']+[m+'_'+k for m in ['limtdd','esop','mqt','qiskit'] for k in ['t','cx','d','time']]
            with (source/'benchmark_n2.csv').open('w',newline='',encoding='utf-8') as f:
                w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
                for tt, cost in [(0,0),(1,7)]:
                    r={k:cost for k in fields};r['truth_table']=tt;w.writerow(r)
            for script, out, extra in [('sample.py','samples',[]),('cal.py','tables',['--mode','normal']),('draw.py','figures',['--mode','normal'])]:
                result=subprocess.run([sys.executable,str(ROOT/'code'/script),'--input-dir',str(source),
                                       '--output-dir',str(Path(tmp)/out),*extra],cwd=tmp,capture_output=True,text=True,
                                      encoding='utf-8',timeout=120)
                self.assert_ok(result)
            self.assertEqual(len(self.read_rows(Path(tmp)/'samples')),2)
            with (Path(tmp)/'tables/average_t_gate_count.csv').open() as f:
                row=next(csv.DictReader(f));self.assertEqual(float(row['DD']),3.5)
            self.assertEqual(len(list((Path(tmp)/'figures').rglob('*.png'))),6)


if __name__ == '__main__':
    unittest.main()
