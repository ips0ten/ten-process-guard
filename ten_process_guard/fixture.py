"""Finite synthetic child processes. Never invoke with untrusted arguments."""
import pathlib
import subprocess
import sys
import tempfile
import time

HOLD = 8.0


def main():
    scenario = sys.argv[1]
    if scenario == 'holder':
        pathlib.Path(sys.argv[2]).write_text('ready', encoding='ascii')
        time.sleep(HOLD)
        return 0
    if scenario not in ('clean', 'nonzero', 'slow', 'stdout', 'stderr', 'both'):
        raise ValueError('unknown scenario')
    print('fixture:stdout', flush=True)
    print('fixture:stderr', file=sys.stderr, flush=True)
    if scenario == 'slow':
        time.sleep(HOLD)
    if scenario in ('stdout', 'stderr', 'both'):
        with tempfile.TemporaryDirectory() as d:
            ready = pathlib.Path(d) / 'ready'
            child = subprocess.Popen(
                [sys.executable, __file__, 'holder', str(ready)],
                stdin=subprocess.DEVNULL,
                stdout=None if scenario in ('stdout', 'both') else subprocess.DEVNULL,
                stderr=None if scenario in ('stderr', 'both') else subprocess.DEVNULL,
            )
            deadline = time.monotonic() + 2.5
            while not ready.exists():
                if child.poll() is not None or time.monotonic() >= deadline:
                    if child.poll() is None:
                        child.kill()
                    child.wait()
                    raise RuntimeError('holder failed to start')
                time.sleep(0.005)
            print('fixture:holder-ready', flush=True)
            print('fixture:holder-ready', file=sys.stderr, flush=True)
            # The fixture intentionally exits while its finite child holds a pipe.
            # Suppress Popen's un-reaped-child warning only in this fixture process.
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', ResourceWarning)
                del child
    return 7 if scenario == 'nonzero' else 0


if __name__ == '__main__':
    raise SystemExit(main())
