# Runtime contrast: direct-child exit versus output-pipe deadlines

Exploratory synthetic study, 24 December 2026. Tested [source revision `7a7bcc4`](https://github.com/ips0ten/ten-process-guard/tree/7a7bcc47835df940bc4510967a98b0dbda9d38bb), including the unchanged probe, fixture and Go/Node adapters. This extends the earlier Go 1.23.2 six-case check and single `both` negative control recorded in [PR #1](https://github.com/ips0ten/ten-process-guard/pull/1); it is not a new algorithm or a claim of a runtime defect.

## Question and protocol

Can the existing synchronous adapters satisfy the same upper time bound when the direct fixture exits normally but a finite descendant retains stdout, stderr, or both? Does a nonzero Go `WaitDelay` change this outcome? Before execution, we specified two repeats of all six fixture cases for each arm: Go `WaitDelay=200ms`, Go `WaitDelay=0`, and Node `spawnSync`. The reference settings were budget 3 s, tolerance 2 s, watchdog 12 s, holder lifetime 8 s. Clean and nonzero cases should complete with codes 0 and 7; the slow case should time out within 5 s; positive Go delay should bound pipe waiting and zero delay should overrun on the three holder cases. Node inherited-pipe results were exploratory; we retained all observations. The deciding measure is the probe's elapsed upper bound of 5 s together with its original outcome/marker checks. A report of `completed` or code 0 alone is not enough.

Each arm was run sequentially within two separately prepared series on the same Linux x86-64 host (kernel 6.18.64), CPython 3.13.5 fixture/probe, Go 1.27.5, Node 24.24.0/libuv 1.52.1. Each ran from an exact source checkout and each Go binary was built separately with `-trimpath`; both binaries had SHA-256 `4276c0cf40c47136b1ad7090919e849385f9b830aaeea5ed23b643173ccbe7bb`. Series were not separate machines and overlapped in time. This is a qualitative contract comparison, not a benchmark of language speed.

## Results

Four observations per scenario and arm (two repeats per series; 72 cases total). All observations contained the fixture's expected stream markers; all 36 inherited-pipe cases contained both holder-ready markers. The full [case-level records](runtime-contrast-linux.json) include each elapsed value, original report digest, outcome, return code, captured fixture strings, classification, and process exit. The only normalization is the local binary argv path. No fixture/parser threshold or adapter was changed.

| Arm | Cases within contract | Holder cases | Observed holder return time (s) | CLI exit both runs |
|---|---:|---|---:|---|
| Go `WaitDelay=200ms` | 24/24 | 12 `pipe_deadline`, code 0 | 0.316–0.540 | 0 |
| Go `WaitDelay=0` | 12/24 | 12 `deadline_overrun`, adapter `completed`, code 0 | 8.080–8.364 | 1 |
| Node `spawnSync` timeout | 24/24 | 12 `timeout`, code 0 | 3.127–3.277 | 0 |

All 12 clean, 12 nonzero and 12 slow controls met the contract. Slow return ranges were 3.023–3.047 s (Go positive delay), 3.017–3.056 s (Go zero delay) and 3.145–3.251 s (Node). No outer-watchdog event, invalid report or missing marker occurred. There were 60 passing cases and 12 deliberately negative control failures, not 72 contract passes. The existing 38 Python unit tests also passed in a separate root run on this source revision.

The Go [versioned documentation](https://pkg.go.dev/os/exec@go1.27.5#Cmd) describes a delay counted from context cancellation or observed child exit, and pipe closure if the delay expires; zero delay permits waiting for EOF. That is consistent with the observed `pipe_deadline` contrasted with `completed` after the descendant finishes. The Node [versioned `spawnSync` documentation](https://nodejs.org/download/release/v24.24.0/docs/api/child_process.html#child_processspawnsynccommand-args-options) describes the synchronous wait, timeout and returned status/error. A Node holder case reported timeout with status 0; that demonstrates why a direct child's successful exit status does not establish that waiting for its output pipes met the deadline. It does not show that the descendant was killed or that all output was collected.

## Reproduction

Use trusted local fixtures only, with the exact source revision above, Go 1.27.5, Node 24.24.0 and CPython 3.13.5. Commands below run all six bundled cases twice per arm; the zero-delay arm deliberately exits 1, so do not hide that result. Run each command separately and record its exit code.

```sh
go build -trimpath -o /tmp/ten-go-wait adapters/go_wait.go
python3.13 -B -W error::ResourceWarning -m ten_process_guard --repeat 2 --budget 3 --tolerance 2 --watchdog 12 -- /tmp/ten-go-wait 200 > go200.json
python3.13 -B -W error::ResourceWarning -m ten_process_guard --repeat 2 --budget 3 --tolerance 2 --watchdog 12 -- /tmp/ten-go-wait 0 > go0.json
python3.13 -B -W error::ResourceWarning -m ten_process_guard --repeat 2 --budget 3 --tolerance 2 --watchdog 12 -- node adapters/node_sync.mjs > node.json
```

Repeat from a separate checkout/build for a second series. The Go archive was checked against the [official download index](https://go.dev/dl/?mode=json) (SHA-256 `174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91`). The normalized data SHA-256 is `feccd9bf9995104157ca52832291a85d9086e88e18e0a24e7bc2edb42445ed32`. Expect qualitative classifications, not identical times on another host.

## Limitations

Only these bounded fixtures on this Linux host and specified versions were exercised. Four observations per cell are not evidence of a population failure rate. The arms have intentionally different wait strategies, different startup costs, and no controlled performance workload. No Windows or macOS test, live production workload, process-tree containment, forced termination of an uncooperative child, output completeness, disk quota or security guarantee is established. Do not infer the Windows CPython inherited-pipe issue is fixed; its separate negative evidence remains in the README. This is an exploratory record, not peer-reviewed research.
