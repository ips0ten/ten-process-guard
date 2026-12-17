"""Regression checks for interoperable, bounded report parsing."""
import json
import sys
import unittest
from ten_process_guard.probe import decode_report, run_case

BASE = {'outcome': 'completed', 'returncode': 0,
        'stdout': 'fixture:stdout\n', 'stderr': 'fixture:stderr\n'}


def report(extra):
    return json.dumps(BASE)[:-1] + ',"extra":' + extra + '}'


class JSONReportTests(unittest.TestCase):
    def test_nonstandard_constants(self):
        for extra in ('NaN', 'Infinity', '-Infinity', '[NaN]', '{"x":Infinity}'):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                decode_report(report(extra))

    def test_numeric_overflow(self):
        for extra in ('1e999', '-1e999', '[1e999]'):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                decode_report(report(extra))

    def test_finite_extensions(self):
        p = decode_report(report('{"x":[1.25,1e-100,null,true]}'))
        self.assertEqual(p['extra']['x'], [1.25, 1e-100, None, True])
        json.dumps(p, allow_nan=False)

    def test_depth_limit(self):
        self.assertEqual(decode_report(report('['*31+'0'+']'*31))['returncode'], 0)
        with self.assertRaises(ValueError):
            decode_report(report('['*32+'0'+']'*32))

    def test_real_supervisor_invalid_reports(self):
        for extra in ('NaN', '1e999', '['*1500+'0'+']'*1500):
            with self.subTest(extra=extra[:10]):
                raw = report(extra)
                result = run_case([sys.executable, '-c', 'print('+repr(raw)+')'], 'clean')
                self.assertEqual(result['classification'], 'invalid_report')
                json.dumps(result, allow_nan=False)

    def test_decoder_recursion_error_contained(self):
        from unittest.mock import patch
        with patch('ten_process_guard.probe.decode_report', side_effect=RecursionError('decoder depth')):
            result = run_case([sys.executable, '-c', 'print("{}")'], 'clean')
        self.assertEqual(result['classification'], 'invalid_report')


if __name__ == '__main__':
    unittest.main()
