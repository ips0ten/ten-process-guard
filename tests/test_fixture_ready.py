"""The ready marker must be published only after its writer is closed."""
import pathlib
import tempfile
import unittest
from unittest import mock

from ten_process_guard import fixture


class ReadyPublicationTests(unittest.TestCase):
    def test_holder_marker_is_invisible_during_write(self):
        with tempfile.TemporaryDirectory() as directory:
            ready = pathlib.Path(directory) / 'ready'
            writes = []

            # A delayed writer exposes the directory entry while its file is
            # open, exactly the interval the parent must not treat as ready.
            # Observe synchronously, without timing or scheduler dependence.
            def slow_write(path, data, *, encoding):
                with path.open('w', encoding=encoding) as stream:
                    writes.append(path)
                    self.assertFalse(ready.exists(), 'ready visible with writer open')
                    stream.write(data)
                    stream.flush()
                    self.assertFalse(ready.exists(), 'ready visible before writer close')
                    return len(data)

            with (mock.patch.object(pathlib.Path, 'write_text', slow_write),
                  mock.patch.object(fixture.sys, 'argv', ['fixture.py', 'holder', str(ready)]),
                  mock.patch.object(fixture.time, 'sleep') as hold):
                self.assertEqual(fixture.main(), 0)

            hold.assert_called_once_with(fixture.HOLD)
            self.assertEqual(len(writes), 1)
            self.assertEqual(writes[0].parent, ready.parent)
            self.assertNotEqual(writes[0], ready)
            self.assertEqual(ready.read_text(encoding='ascii'), 'ready')
            self.assertEqual(set(ready.parent.iterdir()), {ready})

    def test_failed_publication_removes_pending_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            ready = pathlib.Path(directory) / 'ready'
            with mock.patch.object(pathlib.Path, 'replace', side_effect=OSError('synthetic publication failure')):
                with self.assertRaisesRegex(OSError, 'synthetic publication failure'):
                    fixture.publish_ready(ready)
            self.assertFalse(ready.exists())
            self.assertEqual(list(ready.parent.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
