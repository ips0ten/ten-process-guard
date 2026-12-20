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

The probe writes its schema-v1 JSON result to stdout as UTF-8 without a BOM,
even when Python's text-stream encoding is overridden.

Use only trusted local adapters and the included fixtures. The watchdog bounds the direct adapter process, not a process tree; the descendants in these fixtures self-exit. The stdout input limit is a report-decoding limit, not a disk quota. Timing is host-dependent, and this prototype makes no cross-platform or performance claims.

## Background

[CPython](https://github.com/python/cpython/issues/76116), [Go](https://github.com/golang/go/issues/50436), and [Node.js](https://github.com/nodejs/node/issues/67197) document related subprocess behavior. The project provides a common diagnostic, not a replacement for mechanisms such as Go's [WaitDelay](https://pkg.go.dev/os/exec#Cmd).

Original source and fixtures were created for Ten with AI assistance. See the [MIT license](LICENSE).
