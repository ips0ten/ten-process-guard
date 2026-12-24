# Frozen protocol: output written after a direct-child snapshot

Base PR #1 head 771eedf910e8c5f05ea9b1ba6a6d176836a9a736, tree
d56ca40d6a771b87e772086e1fc5b2b4d384808d. New trusted synthetic
fixture, no changes to previous adapters, classifier, fixtures,
thresholds, or evidence. Linux CPython 3.13.5 only. No network.

Each direct child creates a real descendant inheriting stdout/stderr
and writes identifiable initial markers; the descendant publishes
its PID and waits for an explicit release marker in a private local
temporary directory. Controller waits for direct child termination
before release; Linux pidfd obtained while descendant waits gives
independent termination evidence (not exit status). Descendant records
whether a snapshot marker existed at its release and writes distinct
late stdout/stderr markers, except the no-write control. Snapshot is
bounded pread from regular temporary files, not seek/read, to avoid
mutating shared offsets while another process holds a writer handle.
Timestamp ordering is supplemental; synchronization is via marker.
Use two repetitions of five fixed cells (10 direct children, 10 real
descendants). Record raw bytes as ASCII strings, timestamps, exit
status of direct child, pidfd readiness, actual pread after descendant
termination and actual pipe output where applicable.

| Cell | Snapshot | After descendant terminates |
|---|---|---|
| File, release after snapshot | initial only (both streams) | initial + late (both) |
| File, release before snapshot | initial + late | initial + late |
| File, no write, release after snapshot | initial only | initial only |
| Pipe, late write after direct child exit before communicate | N/A | initial + late captured |
| Pipe, no write | N/A | initial only captured |

Pipe comparison uses direct process wait then release then communicate;
it is matched on fixture ordering, not the original capture_output
adapter/protocol. Small bounded outputs prevent pipe-fill deadlock in
these controlled fixtures only. No performance claim. Descendant's
wait and controller synchronization have bounded timeouts, direct
child cleanup via terminate/kill wait if necessary; descendant self-
exits on timeout, controller best effort waits pidfd after release.
No process-tree containment, stream completeness guarantee, arbitrary
command execution, disk quota, or Windows result. Record all outcomes;
a mismatched expectation is a failed probe, not a rewritten result.
