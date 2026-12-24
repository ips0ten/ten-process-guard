# Frozen contrast protocol (before first run)
Exact Ten Process Guard #1 head aedfb8849ec1d4730843dc5819877e19dd00e5cc,
tree e774aa2e49ab9cf7417374397b0aa3ca8a5264a5. Preserve six fixtures,
CPython reference adapter, classifier, 3.0-second budget, 2.0-second
tolerance and 12.0-second outer adapter watchdog. Local CPython 3.13.5
Linux x86_64; Windows later via separate same-repository-only workflow.

One contrasting worker is permitted to launch only the exact included
fixture, same Python interpreter, budget and six known scenario names.
Run the original reference via probe.run_case, compare file-backed
stdout and stderr using TemporaryFile and subprocess.run(timeout).
Snapshot both files after direct child returns or is killed and waited;
the holder fixture writes nothing beyond readiness. Not a general
capture API, no limit on bytes written to disk. A bounded read protects
our diagnostic only. The fixture descendants sleep eight seconds and
self-exit; allow HOLD + 0.25 seconds after the later adapter returns in
each holder pair. No process tree cleanup or disappearance assertion.

Two repetitions per six scenarios, one reference and one spool in each
pair, reverse order on second repetition (24 adapter launches, 12
pairs). Native fixture output, outcomes, returncodes, classifications,
outer elapsed, budget, tolerance, watchdog, diagnostics, Python version
and platform recorded. Use existing probe classifier unchanged.
Expected controls: clean completed 0, nonzero completed 7, slow timeout
with original markers, and within_contract for both models. Expected
holder reference timeout (no code), exact readiness markers; original
classifier within_contract in Linux probe (Windows may be
deadline_overrun, preserve actual classification). Expected holder
file spool completed 0, both readiness markers, unexpected_outcome
under unchanged timing/contract. That difference tests direct-child
scope, not success under the inherited-pipe contract. Unexpected
outcomes or marker differences must be recorded, not normalized into
expected ones; diagnostic match separate from contract pass.
Fixture readiness/elapsed varies by host; no speed claims or guarantee
on Windows. No untrusted commands, no third-party code, no network or
remote writes.
