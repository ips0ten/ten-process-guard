"""Regression tests for false positive adapter reports."""
import json
import sys
import unittest
from ten_process_guard.probe import classify, run_case, unique_object, validate

BASE = dict(outcome='timeout', returncode=None,
            stdout='fixture:stdout\nfixture:holder-ready\n',
            stderr='fixture:stderr\nfixture:holder-ready\n')


class ProtocolTests(unittest.TestCase):
    def test_required_returncode(self):
        for outcome in ('completed', 'timeout', 'pipe_deadline', 'error'):
            p = dict(BASE, outcome=outcome)
            del p['returncode']
            with self.subTest(outcome=outcome), self.assertRaises(ValueError):
                validate(p)

    def test_completed_returncode(self):
        with self.assertRaises(ValueError):
            validate(dict(BASE, outcome='completed'))
        for rc in (0, 7, -9):
            self.assertEqual(validate(dict(BASE, outcome='completed', returncode=rc))['returncode'], rc)

    def test_explicit_null_for_timeout(self):
        self.assertEqual(validate(BASE), BASE)

    def test_duplicate_keys(self):
        for raw in ('{"outcome":"error","outcome":"timeout"}',
                    '{"returncode":1,"returncode":null}',
                    '{"nested":{"x":1,"x":2}}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                json.loads(raw, object_pairs_hook=unique_object)

    def test_unique_report(self):
        self.assertEqual(json.loads(json.dumps(BASE), object_pairs_hook=unique_object), BASE)

    def test_marker_prefix_suffix(self):
        for stream in ('stdout', 'stderr'):
            for prefix, suffix in (('not-', ''), ('', '-not'), (' ', ''), ('', ' ')):
                p = dict(BASE)
                p[stream] = '\n'.join(prefix + line + suffix for line in p[stream].splitlines())
                with self.subTest(stream=stream, prefix=prefix, suffix=suffix):
                    self.assertEqual(classify('both', p, .1, 3, 2), 'inconclusive_missing_markers')

    def test_ready_marker_exact(self):
        for stream in ('stdout', 'stderr'):
            p = dict(BASE)
            p[stream] = p[stream].replace('fixture:holder-ready', 'not-fixture:holder-ready')
            self.assertEqual(classify('both', p, .1, 3, 2), 'inconclusive_missing_markers')

    def test_crlf_and_extra_diagnostics(self):
        p = {**BASE, 'stdout': 'diagnostic\r\n' + BASE['stdout'].replace('\n', '\r\n')}
        self.assertEqual(classify('both', p, .1, 3, 2), 'within_contract')

    def test_duplicate_key_real_supervisor(self):
        raw = json.dumps(BASE)[:-1] + ',"outcome":"error"}'
        r = run_case([sys.executable, '-c', 'print(' + repr(raw) + ')'], 'both')
        self.assertEqual(r['classification'], 'invalid_report')

    def test_missing_key_real_supervisor(self):
        p = dict(BASE)
        del p['returncode']
        r = run_case([sys.executable, '-c', 'print(' + repr(json.dumps(p)) + ')'], 'both')
        self.assertEqual(r['classification'], 'invalid_report')


if __name__ == '__main__':
    unittest.main()
