# v0.3.0 audit corrections

Work is isolated on `dev` in `nhr-rt-dev`; stable `main` is not modified or merged.
The original audit has 18 numbered findings, F01–F18. Duplication observations
are cleanup candidates, not a nineteenth numbered defect.

| Batch | Findings | Disposition and evidence |
|---|---|---|
| 1: safety lifecycle | F01, F02, F03, F07, F10 | Corrected stop/persistence ordering, conservative energized-state tracking, supervised SoP disable, closed shutdown admission, and transactional start reservation. 70 targeted/integration tests passed (82.48 s), including seven new regressions. No physical connection. |
| 2: inputs and source faults | F04, F05, F08, F09 | Strict finite quantities and Boolean gates, finite backend readbacks, first CSV row checks, and atomic unsafe/rejected-source latching. 111 tests passed (31.03 s), including 15 additional regressions. |
| 3: bundle and local HTTP | F11, F12, F18 | Parse profile and dynamic CSV from captured bytes. Reject foreign Host/Origin and non-JSON control media types. Reject unsupported IPv6 listener clearly. 97 of 98 initial integration tests passed; only diagnostic wording failed, corrected and confirmed with 43 monitor/audit tests passing. Six new regressions. |
| 4: acquisition, evidence and observers | F13, F14, F15, F16, F17 | Renewal requires acquisition progress; commanded transitions invalidate CSV status cache; SSE silent reads have a one-second bound and close reports timeout; empty required providers/non-finite interlock clocks fail closed; online statistics, streamed sequence/stage extraction and streamed artifact hashing replace unbounded lifecycle allocations. 109 existing/targeted tests and 35 audit regressions passed, including seven new cases and a 30,000-row extraction below 1 MiB traced peak. |
| 5: blocked worker and evidence follow-up | F06; F01/F10 follow-up | Backend calls have a configurable finite wait (default 10 s); timeout fences further non-stop operations and stale queued writes. Stop/close remain queued on the owner thread; closing a hung worker returns an explicit unverified error. No auto-reconnect after fencing. Initial execution persistence failure releases the reservation; arm deadline stop precedes evidence callbacks. 64 instrument/lease/audit tests then all 39 audit regressions passed. Physical interruption of an already-running COM call remains outside the software guarantee and depends on independent hardware protection/procedure. |
| 6: shared lifecycle and final validation | Duplication review; all findings | Standalone CLI delegates to the same runtime executor; service-only restrictions remain. Removed 126 net lines from execution.py and documented the changed contracts. Final suite: **277 passed, 2 skipped in 149.39 s**, including 39 added regression cases. The earlier full run had one known Windows oversized-body socket abort; that case passed three isolated retries and the complete final run. Wheel build/import, monitor assets, validation module and all seven entry points verified. |

All F01–F18 have a software correction/disposition. F06 does **not** establish driver-independent physical output-off; supervised watchdog/driver-loss qualification remains a release evidence item. The final wheel check retained metadata version 0.2.0: no version publication was performed. Physical qualification remains separate from these software tests; no release or stable-checkout merge is performed by a batch commit.

## Commits and review boundary

- `b8d34d6`: retained roadmap/audit baseline on dev.
- `52ba62e`: safety lifecycle (F01/F02/F03/F07/F10).
- `732b779`: inputs and atomic source latching (F04/F05/F08/F09).
- `6888ef7`: frozen bundle and local HTTP (F11/F12/F18).
- `d240f7e`: acquisition/evidence/observer consistency (F13–F17).
- `238e24a`: bounded/fenced backend worker and evidence follow-up (F06/F01/F10).
- Final commit: shared lifecycle consolidation, current operator/architecture
  contracts and this validation record (listed in Git history).

The package verification built `nhr9300-0.2.0-py3-none-any.whl` locally with
SHA-256 `853a441ae86fb9e80ee183b549f216f481eb025c8d5fa30d391ccdb5e76d07f2`.
It was imported directly from the wheel; no installation or publication occurred.
The temporary build is removed after verification.

Remaining release work is evidence/review, not another expansion milestone:
review the finite per-call timeout against the actual driver configuration;
retain physical watchdog/driver-loss and affected stop/SoP response evidence;
qualify the largest supported session timing if claiming 8/12-hour capacity;
perform final operator UI review; then authorize stable integration, version bump
and publication. M6.5 remains excluded. No physical equipment was connected,
no approved local profile was edited, no push and no merge to main occurred.


## October 8 follow-up: snapshot acknowledgements during physical preflight

The operator's `preflight-20261008T144404-35563947` completed successfully with
verified final safe state. The nominal runner never sent a workflow start:
its dedicated snapshot publisher timed out waiting for an acknowledgement.
The service had already accepted gate sequence 9 at 14:44:05.884546 UTC, but
synchronous observer notification then waited for the facade lock during
preflight cleanup. The same synchronous notification path also handles live BMS snapshots.

Snapshot validation and unsafe-source latching remain synchronous. Only the
observer notification now uses the existing bounded runtime publisher. The
interlock event type and payload schema are preserved through a shared builder;
no additional thread or queue is introduced and no freshness limit is extended.
Two HTTP regression cases hold the facade lock while publishing healthy and
unsafe-then-healthy inputs: receipts complete without that lock, the unsafe
input remains latched, and the ordinary interlock event follows lock release.
Focused verification: 56 audit/external-interlock tests passed in 16.22 s.

The local ignored runner now retains the preflight report before raising a
publisher error. The failed runner's historical preflight files were copied to
its evidence folder without modifying the originals. The local suite also has
an operator-invoked controlled service shutdown helper for applying updates.
No physical service restart, shutdown or workflow was performed by Codex during
this fix. The operator must stop the old service before regenerating approval
hashes for the new commit, restart explicitly and repeat nominal acceptance.

Final complete software suite for this follow-up: **279 passed, 2 skipped in 162.77 s**.
The first full check exposed the interlock-event type/order compatibility issue
(278 passed, one failed); it was repaired before the complete final run.
The two added lock/receipt cases bring the audit regression file to 41 cases.


## October 8 audit closeout

The [final closeout](V0_3_0_AUDIT_CLOSEOUT.md) supersedes the earlier remaining
physical-evidence worklist for the accepted release scope. Candidate `eb824d7`
passed final revalidation: **279 passed, 2 skipped in 156.73 s**, with 41 audit
regression cases. Nine physical runs and their defined reserves are accepted;
copied evidence, frozen inputs and 52 finalized manifest entries were rehashed
without discrepancies. Watchdog recovery remains interrupted and is accepted
through independent CAN/operator evidence. Audit closed; cleanup, final release
package/UI checks, integration and publication remain separate next steps.
