# Ten Process Guard

Ten Process Guard is a research prototype for checking how local subprocess wrappers handle deadlines and inherited output pipes. It runs the same six small fixtures through Python, Node.js, and Go adapters and reports the results as JSON. It is not a process supervisor or a sandbox.

## Quick start

From the checkout, with Python 3.13 or newer:

```sh
python3.13 -W error::ResourceWarning -m unittest discover -s tests -v
python3.13 -m ten_process_guard -- python3.13 -m ten_process_guard.python_adapter
```

The source wrapper `python3.13 probe.py` is equivalent. Optional adapters run the same fixtures:

```sh
python3.13 probe.py -- node adapters/node_sync.mjs
go build -o /tmp/ten-go-wait adapters/go_wait.go
python3.13 probe.py -- /tmp/ten-go-wait 200
python3.13 probe.py --scenario both -- /tmp/ten-go-wait 0
```

The last command is a negative control: without Go's `WaitDelay`, it can exit 1 because inherited pipes stay open beyond the probe's deadline. That does not indicate a Go bug. The six cases cover normal exit, nonzero exit, a slow direct child, and descendants holding stdout, stderr, or both open.

To build a local wheel, run `python3.13 -m pip wheel --no-deps --wheel-dir dist .` in a Python 3.13+ environment with pip. Installing that wheel provides the `ten-process-guard` command. The Python package has no runtime dependencies; the Node and Go adapters are source examples, not wheel contents. This is a development snapshot, not a PyPI release.

To verify the wheel from a separate temporary virtual environment, run
`python3.13 audit_installed.py --smoke-only dist/ten_process_guard-0.1.0.dev2-py3-none-any.whl`
(use `python` on Windows). The smoke audit checks metadata, both installed
entry points, clean and nonzero cases, and a missing-adapter negative control.
Omit `--smoke-only` to require all six timing fixtures to meet the contract;
this is not a guaranteed result on every OS. The wheel smoke does not check
inherited-pipe deadlines or descendant containment; use the separate native
adapter probe for that evidence. Run the audit in a trusted environment; it
clears common Python import-path overrides for the child commands, but is
not a sandbox for an untrusted wheel or caller.

## Adapter contract

The probe appends `budget_seconds executable arg...` to the adapter command. The adapter runs the supplied fixture and emits exactly one UTF-8 JSON object without a BOM:

```json
{"outcome":"completed","returncode":0,"stdout":"fixture:stdout\n","stderr":"fixture:stderr\n"}
```

The outcome is `completed`, `timeout`, `pipe_deadline`, or `error`. A completed report requires an integer return code; for other outcomes, an unknown return code may be `null`. The default timing is a 3-second budget, 2-second tolerance, and 12-second outer watchdog; adapter startup is included. Exit 0 means all selected cases met this probe's contract. Exit 1 means at least one did not. Use `--scenario` to select cases or `--repeat` for repeated observations.

The elapsed-time check is an upper bound: with the defaults, the adapter may
return in up to 5 seconds, including startup. Passing the `slow` fixture does
not prove the child received a full 3-second grace period or show when
cancellation began. For inherited-pipe fixtures, closing pipes earlier can be
correct after the direct child exits (for example, the Go adapter's `WaitDelay`
can start at that exit).

### Interpreting the Windows Python probe

The Python adapter deliberately measures the standard library's
`subprocess.run(..., capture_output=True, timeout=...)` behavior, not a
platform-specific workaround. The [December 20, 2026 Windows x64 probe
(CPython 3.13.5)](https://github.com/ips0ten/ten-process-guard/actions/runs/50609558321)
reported:

| Scenario | Elapsed | Classification |
| --- | ---: | --- |
| `clean` | 0.110 s | `within_contract` |
| `slow` | 3.057 s | `within_contract` |
| `both` | 8.144 s | `deadline_overrun` |

The configured upper bound was 5 seconds (3-second budget plus 2-second
tolerance). Both inherited-pipe readiness markers were captured, and
the probe exited 1; the response was a valid timeout report, not an
outer-watchdog event. In [CPython 3.13.5's implementation](https://github.com/python/cpython/blob/v3.13.5/Lib/subprocess.py),
Windows timeout handling kills the direct child and then collects pipe
output without a second timeout. Descendants can keep the pipes open,
consistent with [CPython issue #87512](https://github.com/python/cpython/issues/87512).
This is evidence of an adapter deadline limitation in that specific run,
not by itself a malfunction of the probe or a claim about every Python
version. Keep the failed classification visible rather than relaxing the
threshold.

To repeat the subset locally:

```sh
python -m ten_process_guard --scenario clean --scenario slow --scenario both -- python -m ten_process_guard.python_adapter
```

The probe writes its schema-v1 JSON result to stdout as UTF-8 without a BOM,
even when Python's text-stream encoding is overridden.

Use only trusted local adapters and the included fixtures. The watchdog bounds the direct adapter process, not a process tree; the descendants in these fixtures self-exit. The stdout input limit is a report-decoding limit, not a disk quota. Timing is host-dependent, and this prototype makes no cross-platform or performance claims.

## Direct-child file-spool contrast

A separate, source-only [file-spool contrast study](research/file-spool-study.md)
compares the unchanged Python reference adapter with direct-child waits
using regular temporary files for stdout and stderr. It uses the same
six trusted fixtures and original timing contract. A completed report
for an inherited-holder fixture is still classified as
`unexpected_outcome`; it is not equivalent to a pipe deadline or a
replacement for the reference adapter. The study records a finite
snapshot, not stream completeness, descendant containment or a disk
quota. Run from the repository checkout:

```sh
python3.13 -B -W error::ResourceWarning file_spool_study.py
```

The contrast diagnostic's exit status describes matching observations,
not contract success; both models' contract results remain explicit.

A separate [late-output handshake study](research/late-snapshot-study.md)
demonstrates why even a successful direct-child file snapshot is not
proof of complete descendant output. It uses a new bounded synthetic
fixture and Linux pidfd termination observation, with before-snapshot
and no-write controls. It is source-only and does not modify the
reference adapter or its deadline contract.

## Go and Node runtime contrast

A separate [runtime contrast study](research/runtime-contrast-study.md) records
72 Linux fixture observations across the existing Go and Node adapters,
including an intentionally failing zero-`WaitDelay` control. This compares
deadline classifications, not runtime speed or descendant containment.

## Background

[CPython](https://github.com/python/cpython/issues/76116), [Go](https://github.com/golang/go/issues/50436), and [Node.js](https://github.com/nodejs/node/issues/67197) document related subprocess behavior. The project provides a common diagnostic, not a replacement for mechanisms such as Go's [WaitDelay](https://pkg.go.dev/os/exec#Cmd).

Original source and fixtures were created for Ten with AI assistance. See the [MIT license](LICENSE).
