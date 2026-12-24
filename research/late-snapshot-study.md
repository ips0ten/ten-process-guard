# Can a direct-child snapshot omit later descendant output?

A bounded synthetic, AI-assisted experiment, not a runtime fix, a
benchmark, or peer-reviewed research. Base PR #1 head
`771eedf910e8c5f05ea9b1ba6a6d176836a9a736`; tree
`d56ca40d6a771b87e772086e1fc5b2b4d384808d`. See
[frozen protocol](late-snapshot-protocol.md). Prior file-spool study,
runtime adapter, classifier, fixtures, and deadline settings are
unchanged.

## Procedure

The fixture launches a direct child that creates a real descendant
holding inherited stdout and stderr. The direct child writes initial
markers and waits for the descendant to publish a readiness file with
its PID, then exits. The descendant waits for a release file in an
isolated temporary directory. The controller observes direct-child
exit and opens the descendant's Linux pidfd while it is still waiting.
The file model uses two regular temporary files.

- **After-snapshot write:** read both files with `os.pread`, publish a
  snapshot marker, then publish the release marker. The descendant
  verifies the snapshot marker exists and writes distinct late markers.
- **Before-snapshot write:** release the descendant, wait for independent
  termination evidence, then read both files.
- **No-write control:** establish the same after-snapshot handshake,
  but without writing late markers.
- **Pipe comparison:** direct child exits, descendant is released, its
  termination is observed and then the controller uses
  `Popen.communicate` on its pipes. Includes late-write and no-write
  cases. This is a matched fixture ordering, not a rerun of the
  existing reference adapter's deadline protocol. The tiny predefined
  outputs avoid pipe-capacity deadlock here, not in arbitrary workloads.

The read uses a fixed offset rather than `seek` so the controller does
not change the inherited shared file offset. A snapshot returns bytes
available at that point; a second read after descendant termination
shows actual final file bytes. Descendant ledger records the release
and write completion independently; the controller separately records
pidfd poll flags. The ledger is **not** proof of process exit.
For the final experiment, POLLIN was observed for every pidfd after
release. A Linux pidfd is readable on termination and can signal
hangup after reaping; the study rejects POLLERR/POLLNVAL and records
the flags. The controller is not the descendant's parent and does not
obtain its exit status or claim it was reaped.

The controller directly waits for its own fixture child and uses
bounded marker, poll and communication waits. On abnormal exit it
attempts release and bounded direct-child cleanup, while the trusted
descendant self-exits on a release timeout. No process-tree containment
or cleanup guarantee for arbitrary workloads is implied.

## Results

Run on CPython 3.13.5 (GCC 14.2.0), Linux 6.18.64 x86_64, glibc 2.41.
Two repetitions of five cells: 10 actual direct children and 10 actual
descendants. All 10/10 reported the preregistered result; each directly
waited child returned 0, and each descendant pidfd showed POLLIN
after release.

| Controlled cell | Snapshot | After descendant termination / pipe collection | Matching |
|---|---|---|---:|
| File, release after snapshot | Initial markers only | Initial + late markers on both streams | 2/2 |
| File, release before snapshot | Initial + late | Initial + late | 2/2 |
| File, no write | Initial only | Initial only | 2/2 |
| Pipe, late write after direct exit | Not applicable | Initial + late | 2/2 |
| Pipe, no write | Not applicable | Initial only | 2/2 |

The critical observation is that both late markers were absent from
the earlier snapshot and present in the *same* temporary files after
the released descendant terminated. The ordering is enforced by the
handshake rather than inferred from elapsed time. It is a
counterexample to equating direct-child completion and a first file
snapshot with complete descendant output. There is no claim that
these markers were lost permanently: holding the file descriptors made
it possible to observe them in a later read.

[Raw final receipt](late-snapshot-linux-py313.json) SHA-256
`72819e5acfc62892a0b5cc9a08ea89b5f181326ccf8b0a889e6c12f3992c2884`.
It records source hash, observed exact ASCII strings, timestamps and
pidfd flags; timestamps are monotonic values on one host, not wall
clock times or a speed benchmark. Final script SHA-256
`ecb011ff9ad71920fcf181198e96c2015ae78fecb60d4027e51fd20051a02aad`.

An initial 10/10 run was retained privately (receipt SHA-256
`7088294e995c5b915dd8fd2c1dcce1fd87e496743c2a576e1769a517df1be81b`,
script `e08ae8dbd0b9a3f6121fda8649cecb214dbfea76c071dae6ca509e44e418aef0`).
The final rerun tightened pidfd event validation and recorded raw
flags, without altering cells or expected marker outcomes. A separate
independent review of a different explicit handshake fixture likewise
matched 18/18 file/pipe post/pre/no-write observations; these are
not pooled with the study's own 10-case panel. An independent replay
of the exact final script also matched 10/10 observations on the same
GCC CPython build (separate receipt retained locally, SHA-256
`2fb8d7b2564c6f7621088b9cbf19a7630135c29902d0c4495ef6328bdfd37cb4`).
The reviewer independently checked timestamp order, poll flags,
marker values and controls in both 10-row receipts.

All 38/38 existing unit tests passed on the same Python interpreter,
and independently on the matching GCC-built system Python.
A separate Clang-built CPython 3.13.5 lacked the pidfd API and rejected
the study before execution; no observations were inferred from it.

## Reproduce and scope

Run on Linux with an interpreter supporting `os.pidfd_open` and
`os.pread` (the experiment requires the kernel facility):

```sh
python3.13 -B -W error::ResourceWarning late_snapshot_study.py > local-late-snapshot.json
python3.13 -B -W error::ResourceWarning -m unittest discover -s tests -v
```

Source references:
[Python os.pidfd_open](https://docs.python.org/3.13/library/os.html#os.pidfd_open),
[Linux pidfd_open man page](https://man7.org/linux/man-pages/man2/pidfd_open.2.html),
[Python os.pread](https://docs.python.org/3.13/library/os.html#os.pread),
[Python Popen.wait](https://docs.python.org/3.13/library/subprocess.html#subprocess.Popen.wait),
[Python communicate](https://docs.python.org/3.13/library/subprocess.html#subprocess.Popen.communicate).

No Windows/macOS, uncontrolled descendants, large streams, late
writes concurrently during a snapshot, quota, security isolation,
or disk-lifetime behavior beyond the small supplied fixture tested.
The experiment is source-only, separate from the CLI and prior
study. It neither changes the original semantics nor provides a
general stream-completeness guarantee.
