"""Trusted Linux-only fixture for direct-child snapshot versus later output."""
import hashlib
import json
import os
from pathlib import Path
import platform
import select
import subprocess
import sys
import tempfile
import time
import warnings

SCRIPT = Path(__file__).resolve()
WAIT = 5.0
LIMIT = 4096
INITIAL = ("initial:stdout\n", "initial:stderr\n")
LATE = ("late:stdout\n", "late:stderr\n")
CELLS = ("files_after", "files_before", "files_none", "pipes_late", "pipes_none")


def publish(name, data):
    path = Path(name)
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(data), encoding="ascii")
    pending.replace(path)


def await_marker(path):
    deadline = time.monotonic() + WAIT
    while not Path(path).exists():
        if time.monotonic() >= deadline:
            raise TimeoutError(f"marker not published: {path}")
        time.sleep(.005)


def write_markers(markers):
    for stream, text in zip((sys.stdout.buffer, sys.stderr.buffer), markers):
        stream.write(text.encode("ascii"))
        stream.flush()


def descendant(cell):
    publish("ready.json", {"pid": os.getpid()})
    await_marker("release.json")
    released = time.monotonic_ns()
    observed_snapshot = Path("snapshot.json").exists()
    if cell.endswith("after") or cell == "files_none":
        if not observed_snapshot:
            raise RuntimeError("release preceded snapshot marker")
    if cell == "files_before" or cell.startswith("pipes"):
        if observed_snapshot:
            raise RuntimeError("unexpected prior file snapshot")
    if not cell.endswith("none"):
        write_markers(LATE)
    publish("done.json", {"release_seen_ns": released,
                         "snapshot_marker_seen": observed_snapshot,
                         "write_finished_ns": time.monotonic_ns(),
                         "wrote_late": not cell.endswith("none")})


def direct(cell):
    write_markers(INITIAL)
    child = subprocess.Popen([sys.executable, "-B", str(SCRIPT), "--descendant", cell],
                             stdin=subprocess.DEVNULL)
    try:
        await_marker("ready.json")
    except BaseException:
        child.kill()
        child.wait(timeout=WAIT)
        raise
    # This trusted fixture intentionally returns while a finite child waits.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ResourceWarning)
        del child


def read_file_snapshot(streams):
    result = [os.pread(stream.fileno(), LIMIT + 1, 0) for stream in streams]
    if any(len(value) > LIMIT for value in result):
        raise RuntimeError("diagnostic snapshot limit exceeded")
    return [value.decode("ascii") for value in result]


def wait_pidfd(fd):
    poll = select.poll()
    poll.register(fd, select.POLLIN)
    flags = 0
    for ready_fd, events in poll.poll(int(WAIT * 1000)):
        if ready_fd == fd:
            flags |= events
    if flags & (select.POLLERR | select.POLLNVAL):
        raise RuntimeError("pidfd poll error")
    return flags


def perform(cell, repetition):
    with tempfile.TemporaryDirectory(prefix="ten-late-snapshot-") as temporary:
        cwd = Path(temporary)
        is_file = cell.startswith("files")
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            streams = (out, err)
            p = subprocess.Popen([sys.executable, "-B", str(SCRIPT), "--direct", cell],
                                 cwd=cwd, stdin=subprocess.DEVNULL,
                                 stdout=out if is_file else subprocess.PIPE,
                                 stderr=err if is_file else subprocess.PIPE)
            fd = None
            release = cwd / "release.json"
            result = {"cell": cell, "repetition": repetition}
            try:
                result["direct_returncode"] = p.wait(timeout=WAIT)
                result["direct_exit_observed_ns"] = time.monotonic_ns()
                if result["direct_returncode"] != 0:
                    raise RuntimeError("direct child failed")
                ready = json.loads((cwd / "ready.json").read_text(encoding="ascii"))
                fd = os.pidfd_open(ready["pid"])
                if select.select([fd], [], [], 0)[0]:
                    raise RuntimeError("descendant unexpectedly terminated before release")
                if is_file and cell != "files_before":
                    result["snapshot"] = read_file_snapshot(streams)
                    result["snapshot_complete_ns"] = time.monotonic_ns()
                    (cwd / "snapshot.json").write_text("{}", encoding="ascii")
                result["release_published_ns"] = time.monotonic_ns()
                release.write_text("{}", encoding="ascii")
                result["pidfd_poll_flags"] = wait_pidfd(fd)
                result["descendant_terminated"] = bool(
                    result["pidfd_poll_flags"] & (select.POLLIN | select.POLLHUP))
                result["descendant_exit_observed_ns"] = time.monotonic_ns()
                if not result["descendant_terminated"]:
                    raise TimeoutError("descendant did not terminate after release")
                result["descendant_witness"] = json.loads(
                    (cwd / "done.json").read_text(encoding="ascii"))
                if is_file:
                    if cell == "files_before":
                        result["snapshot"] = read_file_snapshot(streams)
                        result["snapshot_complete_ns"] = time.monotonic_ns()
                    result["after_descendant"] = read_file_snapshot(streams)
                else:
                    stdout, stderr = p.communicate(timeout=WAIT)
                    result["pipe_output"] = [stdout.decode("ascii"), stderr.decode("ascii")]
                return result
            finally:
                # Exception cleanup remains bounded; descendants also self-exit
                # after their own marker wait. No general containment.
                if not release.exists():
                    release.write_text("{}", encoding="ascii")
                if p.poll() is None:
                    p.kill()
                    p.wait(timeout=WAIT)
                for stream in (p.stdout, p.stderr):
                    if stream is not None:
                        stream.close()
                if fd is not None:
                    try:
                        if not wait_pidfd(fd) & (select.POLLIN | select.POLLHUP):
                            raise TimeoutError("descendant cleanup wait expired")
                    finally:
                        os.close(fd)


def expected(row):
    cell = row["cell"]
    initial = list(INITIAL)
    full = [a + b for a, b in zip(INITIAL, LATE)]
    witness = row["descendant_witness"]
    ordering = (row["direct_exit_observed_ns"] <= row["release_published_ns"]
                <= witness["release_seen_ns"] <= witness["write_finished_ns"]
                <= row["descendant_exit_observed_ns"])
    if not (ordering and row["direct_returncode"] == 0 and row["descendant_terminated"]
            and witness["wrote_late"] == (not cell.endswith("none"))):
        return False
    if cell in ("files_after", "files_none"):
        return (witness["snapshot_marker_seen"]
                and row["direct_exit_observed_ns"] <= row["snapshot_complete_ns"]
                <= row["release_published_ns"]
                and row["snapshot"] == initial
                and row["after_descendant"] == (initial if cell == "files_none" else full))
    if cell == "files_before":
        return (not witness["snapshot_marker_seen"]
                and row["descendant_exit_observed_ns"] <= row["snapshot_complete_ns"]
                and row["snapshot"] == full and row["after_descendant"] == full)
    return (not witness["snapshot_marker_seen"]
            and row["pipe_output"] == (initial if cell == "pipes_none" else full))


def study():
    if sys.platform != "linux" or not hasattr(os, "pidfd_open"):
        raise SystemExit("this source-only study requires Linux pidfd support")
    rows = []
    for rep in (1, 2):
        for cell in CELLS:
            try:
                row = perform(cell, rep)
                row["matches"] = expected(row)
            except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
                row = {"cell": cell, "repetition": rep, "error": type(exc).__name__,
                       "detail": str(exc), "matches": False}
            rows.append(row)
    matches = all(row["matches"] for row in rows)
    receipt = {"schema_version": 1, "python": sys.version.split()[0],
               "platform": platform.platform(),
               "pidfd_termination_flags": {"POLLIN": select.POLLIN, "POLLHUP": select.POLLHUP},
               "source_sha256": hashlib.sha256(
                   SCRIPT.read_bytes()).hexdigest(), "matches": matches, "rows": rows}
    sys.stdout.buffer.write((json.dumps(receipt, indent=2) + "\n").encode("utf-8"))
    return 0 if matches else 1


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[2] in CELLS and sys.argv[1] == "--direct":
        direct(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[2] in CELLS and sys.argv[1] == "--descendant":
        descendant(sys.argv[2])
    elif len(sys.argv) == 1:
        raise SystemExit(study())
    else:
        raise SystemExit("run without arguments")
