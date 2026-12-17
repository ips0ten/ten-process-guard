"""UTF-8 wire-format regression checks for trusted adapter reports."""
import json
import os
import subprocess
import sys
import unittest

from ten_process_guard.probe import decode_report, run_case

BASE = dict(outcome='completed', returncode=0,
            stdout='fixture:stdout\n', stderr='fixture:stderr\n')


def encoded(**extra):
    return json.dumps(dict(BASE, **extra)).encode('utf-8')


class UnicodeWireTests(unittest.TestCase):
    def test_utf8_only(self):
        for encoding in ('utf-16', 'utf-16-le', 'utf-16-be', 'utf-32',
                         'utf-32-le', 'utf-32-be', 'utf-8-sig'):
            with self.subTest(encoding=encoding), self.assertRaises(ValueError):
                decode_report(json.dumps(BASE).encode(encoding))

    def test_invalid_utf8(self):
        with self.assertRaises(ValueError):
            decode_report(b'{"x":"\xed\xa0\x80"}')

    def test_surrogate_values(self):
        for value in ('\ud800', '\udfff', ['\ud800'], {'x': '\udfff'}):
            with self.subTest(value=repr(value)), self.assertRaises(ValueError):
                decode_report(encoded(extra=value))

    def test_surrogate_keys(self):
        for key in ('\ud800', '\udfff'):
            with self.subTest(key=repr(key)), self.assertRaises(ValueError):
                decode_report(encoded(extra={key: 1}))

    def test_valid_multilingual_and_astral(self):
        value = '\u0639\u0631\u0628\u064a\U0001f600\u6c34'
        p = dict(BASE, extra={value: [value]})
        for ensure_ascii in (False, True):
            raw = json.dumps(p, ensure_ascii=ensure_ascii).encode('utf-8')
            self.assertEqual(decode_report(raw), p)
            self.assertEqual(decode_report(raw.decode('utf-8')), p)

    def test_outcome_type(self):
        for outcome in ([], {}, 0, True, None):
            with self.subTest(outcome=outcome), self.assertRaises(ValueError):
                decode_report(encoded(outcome=outcome))

    def test_supervisor_rejects_nonportable_reports(self):
        for raw in (json.dumps(BASE).encode('utf-8-sig'),
                    json.dumps(BASE).encode('utf-16'),
                    json.dumps(BASE).encode('utf-32'),
                    encoded(extra='\ud800'), encoded(extra={'\udfff': 0}),
                    b'{"x":"\xff"}'):
            with self.subTest(raw=repr(raw[:30])):
                cmd = [sys.executable, '-c',
                       'import sys;sys.stdout.buffer.write('+repr(raw)+')']
                result = run_case(cmd, 'clean')
                self.assertEqual(result['classification'], 'invalid_report')
                json.dumps(result, allow_nan=False).encode('utf-8')

    def test_cli_utf8_under_inherited_output_encoding(self):
        command = [sys.executable, '-m', 'ten_process_guard', '--scenario', 'clean',
                   '--', sys.executable, '-m', 'ten_process_guard.python_adapter']
        for encoding in ('utf-8-sig', 'utf-16-le', 'utf-32-le'):
            with self.subTest(encoding=encoding):
                result = subprocess.run(
                    command, capture_output=True, timeout=20,
                    env=dict(os.environ, PYTHONIOENCODING=encoding),
                )
                self.assertEqual(result.returncode, 0, (result.stdout, result.stderr))
                self.assertFalse(result.stdout.startswith(b'\xef\xbb\xbf'))
                report = json.loads(result.stdout.decode('utf-8', 'strict'))
                self.assertEqual(report['schema_version'], 1)
                case, = report['cases']
                self.assertEqual(case['classification'], 'within_contract')
                self.assertIn('fixture:stdout', case['adapter_result']['stdout'].splitlines())
                self.assertIn('fixture:stderr', case['adapter_result']['stderr'].splitlines())

    def test_supervisor_valid_report(self):
        raw = encoded(extra='\U0001f600')
        cmd = [sys.executable, '-c',
               'import sys;sys.stdout.buffer.write('+repr(raw)+')']
        self.assertEqual(run_case(cmd, 'clean')['classification'], 'within_contract')


if __name__ == '__main__':
    unittest.main()
