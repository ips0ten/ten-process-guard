"""Bounded comparison of reference pipe capture and direct-child file snapshots."""
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

from ten_process_guard.probe import FIXTURE, HOLD, SCENARIOS, run_case

BUDGET, TOLERANCE, WATCHDOG = 3.0, 2.0, 12.0
HOLDERS = ("stdout", "stderr", "both")
SCRIPT = Path(__file__).resolve()
READ_LIMIT = 65536


def worker(args):
    # A fixture-only contrast, not a general adapter that accepts executables.
    if (len(args) != 4 or args[0] != str(BUDGET) or Path(args[1]).resolve() != Path(sys.executable).resolve()
            or Path(args[2]).resolve() != FIXTURE or args[3] not in SCENARIOS):
        raise SystemExit("only the built-in trusted fixtures may be used")
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            result = subprocess.run(
                [sys.executable, str(FIXTURE), args[3]],
                stdout=out, stderr=err, timeout=BUDGET)
            response = {"outcome": "completed", "returncode": result.returncode}
        except subprocess.TimeoutExpired:
            response = {"outcome": "timeout", "returncode": None}
        # A finite diagnostic snapshot, not a disk quota or a promise of EOF.
        for name, stream in (("stdout", out), ("stderr", err)):
            stream.seek(0)
            raw = stream.read(READ_LIMIT + 1)
            if len(raw) > READ_LIMIT:
                raise SystemExit("fixture snapshot exceeds diagnostic limit")
            response[name] = raw.decode("utf-8", "replace")
    sys.stdout.buffer.write((json.dumps(response) + "\n").encode("utf-8"))


def expected_observation(scenario, model, row):
    result = row.get("adapter_result", {})
    markers = "fixture:holder-ready\n" if scenario in HOLDERS else ""
    if (result.get("stdout") != "fixture:stdout\n" + markers
            or result.get("stderr") != "fixture:stderr\n" + markers
            or row.get("adapter_stderr")):
        return False
    if scenario in ("clean", "nonzero"):
        return (result.get("outcome") == "completed"
                and result.get("returncode") == (0 if scenario == "clean" else 7)
                and row.get("classification") == "within_contract")
    if scenario == "slow":
        return (result.get("outcome") == "timeout"
                and result.get("returncode") is None
                and row.get("classification") == "within_contract")
    if model == "files":
        return (result.get("outcome") == "completed"
                and result.get("returncode") == 0
                and row.get("classification") == "unexpected_outcome")
    # The reference deadline failure on Windows is deliberately retained.
    # This tests an observed report, not whether it met the existing contract.
    allowed = ("within_contract", "deadline_overrun") if sys.platform == "win32" else ("within_contract",)
    return (result.get("outcome") == "timeout"
            and result.get("returncode") is None
            and row.get("classification") in allowed)


def study():
    adapters = {
        "reference": [sys.executable, "-m", "ten_process_guard.python_adapter"],
        "files": [sys.executable, str(SCRIPT), "--file-worker"],
    }
    rows = []
    for repetition in (1, 2):
        for scenario in SCENARIOS:
            order = ("reference", "files") if repetition == 1 else ("files", "reference")
            for model in order:
                row = run_case(adapters[model], scenario, BUDGET, TOLERANCE, WATCHDOG)
                row.update(repetition=repetition, model=model,
                           observation_matches=expected_observation(scenario, model, row))
                rows.append(row)
            if scenario in HOLDERS:
                # Finite holders self-exit. Avoid accumulating them across pairs.
                # This delay is outside both measurements, not containment.
                time.sleep(HOLD + 0.25)
    matches = all(row["observation_matches"] for row in rows)
    source_files = [SCRIPT, FIXTURE, FIXTURE.with_name("python_adapter.py"),
                    FIXTURE.with_name("probe.py")]
    source_hashes = {p.relative_to(SCRIPT.parent).as_posix():
                     hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files}
    output = dict(schema_version=1, purpose="contrast_not_adapter_contract",
                  source_sha256=source_hashes,
                  python=sys.version.split()[0], platform=platform.platform(),
                  budget_s=BUDGET, tolerance_s=TOLERANCE, watchdog_s=WATCHDOG,
                  holder_pair_wait_s=HOLD + 0.25,
                  reference_contract_pass=all(r["classification"] == "within_contract"
                                              for r in rows if r["model"] == "reference"),
                  files_contract_pass=all(r["classification"] == "within_contract"
                                          for r in rows if r["model"] == "files"),
                  observations_match=matches, cases=rows)
    sys.stdout.buffer.write((json.dumps(output, indent=2, allow_nan=False) + "\n").encode("utf-8"))
    return 0 if matches else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["--file-worker"]:
        worker(sys.argv[2:])
    elif len(sys.argv) == 1:
        raise SystemExit(study())
    else:
        raise SystemExit("run without arguments from the repository root")
