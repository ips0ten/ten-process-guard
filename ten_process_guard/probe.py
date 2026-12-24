"""Measure deadline contracts of subprocess adapters using bounded fixtures."""
import argparse
import json
import math
from pathlib import Path
from .fixture import HOLD
import subprocess
import sys
import tempfile
import time

SCENARIOS = ('clean', 'nonzero', 'slow', 'stdout', 'stderr', 'both')
FIXTURE = Path(__file__).with_name('fixture.py').resolve()
OUTCOMES = {'completed', 'timeout', 'pipe_deadline', 'error'}


def validate(payload):
    if (not isinstance(payload, dict) or not isinstance(payload.get('outcome'), str)
            or payload['outcome'] not in OUTCOMES):
        raise ValueError('invalid outcome')
    if 'returncode' not in payload:
        raise ValueError('missing returncode')
    rc = payload['returncode']
    if rc is not None and type(rc) is not int:
        raise ValueError('invalid returncode')
    if payload['outcome'] == 'completed' and rc is None:
        raise ValueError('completed outcome requires returncode')
    if any(not isinstance(payload.get(k), str) for k in ('stdout', 'stderr')):
        raise ValueError('invalid captured output')
    return payload


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key: ' + key)
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError('non-standard JSON constant: ' + value)


def finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError('JSON number exceeds finite float range')
    return number


def decode_report(raw):
    # The adapter wire protocol is UTF-8 without a BOM, not UTF-16/32.
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode('utf-8', errors='strict')
    payload = json.loads(raw, object_pairs_hook=unique_object,
                         parse_constant=reject_constant, parse_float=finite_float)
    # Keep extension values shallow enough for downstream JSON encoders.
    stack = [(payload, 0)]
    while stack:
        value, depth = stack.pop()
        if depth > 32:
            raise ValueError('JSON report exceeds maximum nesting depth (32)')
        if isinstance(value, str):
            # Reject unpaired UTF-16 surrogates, including escaped JSON values.
            value.encode('utf-8', errors='strict')
        elif isinstance(value, dict):
            for key in value:
                key.encode('utf-8', errors='strict')
            stack.extend((item, depth + 1) for item in value.values())
        elif isinstance(value, list):
            stack.extend((item, depth + 1) for item in value)
    return validate(payload)


def classify(scenario, payload, elapsed, budget, tolerance):
    if payload['outcome'] == 'error':
        return 'adapter_error'
    if elapsed > budget + tolerance:
        return 'deadline_overrun'
    stdout_lines = payload['stdout'].splitlines()
    stderr_lines = payload['stderr'].splitlines()
    markers = ('fixture:stdout' in stdout_lines and
               'fixture:stderr' in stderr_lines)
    if scenario in ('stdout', 'stderr', 'both'):
        markers = markers and all('fixture:holder-ready' in lines for lines in (stdout_lines, stderr_lines))
    if not markers:
        return 'inconclusive_missing_markers'
    if scenario in ('clean', 'nonzero'):
        expected = 0 if scenario == 'clean' else 7
        return ('within_contract' if payload['outcome'] == 'completed' and
                payload['returncode'] == expected else 'unexpected_outcome')
    return ('within_contract' if payload['outcome'] in ('timeout', 'pipe_deadline')
            else 'unexpected_outcome')


def run_case(adapter, scenario, budget=3.0, tolerance=2.0, watchdog=12.0):
    if scenario not in SCENARIOS:
        raise ValueError('unknown scenario')
    if not all(math.isfinite(x) and x > 0 for x in (budget, tolerance, watchdog)):
        raise ValueError('timings must be positive and finite')
    if budget + tolerance >= HOLD:
        raise ValueError('budget plus tolerance must be shorter than fixture hold')
    if watchdog <= budget + tolerance:
        raise ValueError('watchdog must exceed budget + tolerance')
    if not adapter or not all(isinstance(x, str) and x for x in adapter):
        raise ValueError('adapter must be a nonempty argv')
    command = [*adapter, str(budget), sys.executable, str(FIXTURE), scenario]
    start = time.monotonic()
    # File capture prevents the supervisor itself waiting for inherited pipe EOF.
    # Only trusted local adapters are supported; they may write arbitrary files.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            result = subprocess.run(command, stdin=subprocess.DEVNULL,
                                    stdout=out, stderr=err, timeout=watchdog)
        except subprocess.TimeoutExpired:
            return {'scenario': scenario, 'elapsed_s': time.monotonic()-start,
                    'classification': 'watchdog_timeout'}
        except OSError as exc:
            return {'scenario': scenario, 'elapsed_s': time.monotonic()-start,
                    'classification': 'launch_error', 'detail': str(exc)}
        elapsed = time.monotonic()-start
        out.seek(0)
        err.seek(0)
        raw = out.read(65537)
        diagnostic = err.read(4096).decode('utf-8', 'replace')
        try:
            if result.returncode or len(raw) > 65536:
                raise ValueError('adapter exited nonzero or report too large')
            payload = decode_report(raw)
        except (ValueError, TypeError, UnicodeError, RecursionError) as exc:
            return {'scenario': scenario, 'elapsed_s': elapsed,
                    'classification': 'invalid_report', 'detail': str(exc),
                    'adapter_stderr': diagnostic}
    return {'scenario': scenario, 'elapsed_s': elapsed, 'budget_s': budget,
            'classification': classify(scenario, payload, elapsed, budget, tolerance),
            'adapter_result': payload, 'adapter_stderr': diagnostic}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeat', type=int, default=1)
    parser.add_argument('--budget', type=float, default=3.0)
    parser.add_argument('--tolerance', type=float, default=2.0)
    parser.add_argument('--watchdog', type=float, default=12.0)
    parser.add_argument('--scenario', choices=SCENARIOS, action='append')
    parser.add_argument('adapter', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    adapter = args.adapter[1:] if args.adapter[:1] == ['--'] else args.adapter
    if not adapter or not 1 <= args.repeat <= 20:
        parser.error('specify adapter argv after -- and repeat between 1 and 20')
    try:
        cases = [dict(run_case(adapter, case, args.budget, args.tolerance,
                               args.watchdog), repetition=i+1)
                 for i in range(args.repeat) for case in (args.scenario or SCENARIOS)]
    except ValueError as exc:
        parser.error(str(exc))
    report = {'schema_version': 1, 'adapter': adapter, 'cases': cases}
    sys.stdout.buffer.write((json.dumps(report, indent=2, allow_nan=False) + '\n').encode('utf-8'))
    return 0 if all(c['classification'] == 'within_contract' for c in cases) else 1


if __name__ == '__main__':
    raise SystemExit(main())
