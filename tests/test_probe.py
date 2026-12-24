import sys
import unittest
from pathlib import Path
from ten_process_guard.probe import classify, run_case, validate

BASE = {'outcome': 'completed', 'returncode': 0,
        'stdout': 'fixture:stdout\nfixture:holder-ready\n',
        'stderr': 'fixture:stderr\nfixture:holder-ready\n'}


class ClassificationTests(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(classify('clean', BASE, .1, .4, .5), 'within_contract')

    def test_nonzero(self):
        self.assertEqual(classify('nonzero', dict(BASE, returncode=7), .1, .4, .5), 'within_contract')
        self.assertEqual(classify('nonzero', BASE, .1, .4, .5), 'unexpected_outcome')

    def test_retained_pipe(self):
        for outcome in ('timeout', 'pipe_deadline'):
            self.assertEqual(classify('both', dict(BASE, outcome=outcome), .4, .4, .5), 'within_contract')
        self.assertEqual(classify('both', BASE, 1.8, .4, .5), 'deadline_overrun')
        self.assertEqual(classify('both', BASE, .4, .4, .5), 'unexpected_outcome')

    def test_marker_required(self):
        self.assertEqual(classify('stdout', dict(BASE, outcome='timeout', stdout='fixture:stdout'), .4, .4, .5), 'inconclusive_missing_markers')

    def test_adapter_error(self):
        self.assertEqual(classify('clean', dict(BASE, outcome='error'), .1, .4, .5), 'adapter_error')

    def test_validate(self):
        self.assertEqual(validate(BASE), BASE)
        for bad in (None, {}, dict(BASE, returncode=True), dict(BASE, stdout=None), dict(BASE, outcome='unknown')):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate(bad)

    def test_bad_arguments(self):
        for kw in ({'budget': float('nan')}, {'budget': 7.0}, {'watchdog': .1}, {'tolerance': 0}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                run_case(['unused'], 'clean', **kw)
        with self.assertRaises(ValueError):
            run_case([], 'clean')
        with self.assertRaises(ValueError):
            run_case(['unused'], 'unknown')


class SupervisorTests(unittest.TestCase):
    def test_launch_error(self):
        r = run_case(['/nonexistent-ten-probe-adapter'], 'clean')
        self.assertEqual(r['classification'], 'launch_error')

    def test_invalid_json(self):
        r = run_case([sys.executable, '-c', 'print("bad")'], 'clean')
        self.assertEqual(r['classification'], 'invalid_report')

    def test_watchdog(self):
        r = run_case([sys.executable, '-c', 'import time;time.sleep(3)'], 'clean', budget=.1, tolerance=.1, watchdog=1.0)
        self.assertEqual(r['classification'], 'watchdog_timeout')

    def test_python_adapter(self):
        p = Path(__file__).resolve().parents[1] / 'adapters' / 'python_run.py'
        for scenario in ('clean', 'nonzero', 'slow', 'stdout', 'stderr', 'both'):
            with self.subTest(scenario=scenario):
                self.assertEqual(run_case([sys.executable, str(p)], scenario)['classification'], 'within_contract')


if __name__ == '__main__':
    unittest.main()
