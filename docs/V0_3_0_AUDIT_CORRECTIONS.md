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

Remaining: shared lifecycle cleanup, full regression and documentation review. F06 physical watchdog/driver-loss qualification remains an explicit release evidence item., followed by duplication cleanup where it
reduces demonstrated drift. Physical qualification remains separate from these
software tests; no release or stable-checkout merge is performed by a batch commit.
