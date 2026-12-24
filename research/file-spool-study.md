# File-spool contrast: distinct deadline semantics

A limited, AI-assisted diagnostic experiment, not peer-reviewed research,
a production adapter, or a proposed replacement for the reference.

## Design

See [frozen protocol](file-spool-protocol.md). Original baseline PR #1
head `aedfb8849ec1d4730843dc5819877e19dd00e5cc` and tree
`e774aa2e49ab9cf7417374397b0aa3ca8a5264a5`. The existing adapter,
fixtures, classifier, budget (3 seconds), tolerance (2 seconds) and
outer watchdog (12 seconds) are unchanged. Source SHA-256:

| File | SHA-256 |
|---|---|
| `ten_process_guard/fixture.py` | `af3704a0efe5a7d93e25ea89ee9cf89bcf3286800080220c3a3d09b83a3b65bf` |
| `ten_process_guard/python_adapter.py` | `eb8cd7786278ed4808c126ed59860b21f36c21f3f18f84a7c44ca8df2c6b0aae` |
| `ten_process_guard/probe.py` | `4ff092d15aa9d57cd36c45662cd9763285deb8bde938d4cdf216d8eb1edbc0c8` |

The original prototype waits for its direct child with output pipes and
can continue waiting for pipe closure held by an inherited descendant.
The contrast waits for the direct child with stdout/stderr redirected
to binary temporary files, then reads those files. It does not need
the descendant to close a pipe. Thus, it may return completed but
does not meet the inherited-pipe scenario's required timeout or
pipe-deadline outcome. That is a real semantic difference, not an
improved reference adapter.

For each of two repetitions, all six existing fixtures are launched
through both models, reversing the model order in the second
repetition. Each row uses the original probe supervisor, so wall time
includes adapter startup, fixture invocation, reading a diagnostic
snapshot and exiting the adapter (including file close).
The comparison worker accepts only the included trusted fixture, fixed
interpreter, original budget and scenario names. Exact stdout and
stderr markers are independently checked. For each holder pair the
study sleeps HOLD+0.25 seconds **outside** both timing measurements to
allow the supplied finite holder to self-exit; it neither tracks
descendants nor verifies their termination.

Reproduce from the source checkout:

```sh
python3.13 -B -W error::ResourceWarning -m unittest discover -s tests -v
python3.13 -B -W error::ResourceWarning file_spool_study.py > local-study.json
```

The JSON records every observation and the original classification.
The diagnostic exit criterion is `observations_match`, while
`reference_contract_pass` and `files_contract_pass` are separate
unchanged-classifier summaries. They must not be conflated. In the
holder cases, a contrast result of `completed` is deliberately
classified as `unexpected_outcome` if its timing is within the bound.
The script fails on unanticipated marker/outcome/classification
differences, rather than substituting a prediction for a measurement.

## Platform boundaries and sources

CPython 3.13 [subprocess documentation](https://docs.python.org/3.13/library/subprocess.html#subprocess.run)
describes capture through pipes and the timeout handling; its
[3.13.5 implementation](https://github.com/python/cpython/blob/v3.13.5/Lib/subprocess.py)
shows the Windows timeout path's subsequent pipe collection without a
second timeout. The [temporary-file documentation](https://docs.python.org/3.13/library/tempfile.html#tempfile.TemporaryFile)
describes platform differences (on non-POSIX, non-Cygwin platforms
TemporaryFile is an alias of NamedTemporaryFile). File lifetimes may
extend when descendants still hold inherited handles; Windows close
and deletion behavior is specifically not inferred from Linux results.

Snapshot reading is safe only for these supplied fixtures, which
write readiness and then do not produce further output. Another
process writing after the snapshot may not be represented, and shared
file offsets or disk consumption can have other effects. The
diagnostic bounds the size of the read, not the bytes written to disk.
No general timeout guarantee, stream completeness, process-tree
containment, resource quota, or security isolation is established.

A separate same-repository Windows hosted diagnostic is supplied,
but the Linux result is not a Windows result. Its success means the
specified observations were verified on that runner, not that either
model passed the pipe contract. If installed, it logs actual original
reference outcomes including `deadline_overrun`; it never rewrites
the original classification. The original Windows native probe
workflow is unchanged. Its path filter may not trigger on a
study-only update, so this is not a claim that the earlier native
probe was rerun on the new SHA. See the original probe's documented
Windows failure in the main README; the study does not erase it.

## Measured evidence

The original 38/38 tests pass on CPython 3.13.5, Linux x86_64
(Clang 20.1.4 build). A preregistered first run reported 24/24
matching observations. Its raw JSON and exact source are retained
locally for provenance (not included in this source tree). The initial
receipt SHA-256 is
`a5b12f3757e8b96bf203478021ae81c251b7ec12b07235665167e2383468cb77`
and initial script SHA-256 is
`268397167964e078ce18bc1d7223a7e78b8e49824bd78320c8f35592df6a0aeb`.
After that run, the fixture-only worker was hardened to resolve the
interpreter path before comparison and execute the verified interpreter
and fixture constants, and source fingerprints were added to the receipt.
This does not change the model, protocol, fixture, classifier, or
thresholds. An invalid worker invocation was rejected (exit 1, empty
stdout). The complete panel was then rerun on the final source.

A separate independent reviewer also executed the six trusted fixtures
in two rounds with both subprocess modes (24 actual direct runs). All
24 expected markers/outcomes were verified; the inherited-holder
reference timed out while file-backed waits returned `completed(0)`.
That review measured the subprocess plus snapshot only, not file
closure and adapter startup; its timings are deliberately not combined
with the study's whole-adapter receipt.

Both study rounds are descriptive observations on a shared host;
independent review/test processes could overlap. Host load was not
controlled and the models do not implement equivalent completion
semantics. Therefore even a much smaller file-spool elapsed time
cannot be interpreted as a speedup of the reference adapter.

### Final Linux result

[Exact final result JSON](file-spool-linux-py313.json), SHA-256
`54ee79bd37536006c7b00f7f223ca3d58c1c64ba10789379c9bc15a6f610569d`.
The receipt fingerprints the final script and all three unchanged
runtime/fixture files. Both repetitions verified all six scenario
observations in both models, 24/24 in total. All adapter diagnostics
were empty. The whole study exited zero because observations matched.
The reference passed 12/12 old contract cases; the file model passed
6/12, with the six holder results remaining `unexpected_outcome`.

| Scenarios, 2 repetitions each | Reference | File model |
|---|---|---|
| Clean | completed(0), 2/2; 0.115–0.115 s | completed(0), 2/2; 0.115–0.272 s |
| Nonzero | completed(7), 2/2; 0.115–0.115 s | completed(7), 2/2; 0.165–0.217 s |
| Slow | timeout, 2/2; 3.084–3.086 s | timeout, 2/2; 3.078–3.106 s |
| Inherited stdout/stderr/both | timeout, 6/6; 3.075–3.145 s | completed(0), 6/6; 0.216–0.290 s |

All cases had the exact expected stdout/stderr snapshot, and all holder
cases had both readiness markers. The final experiment's stderr was
empty. No Windows hosted result, macOS result, disk-quota measurement,
or observation of post-snapshot output is included here.
