# v0.3.0 audit corrections

Work is isolated on `dev` in `nhr-rt-dev`; stable `main` is not modified or merged.
The original audit has 18 numbered findings, F01–F18. Duplication observations
are cleanup candidates, not a nineteenth numbered defect.

| Batch | Findings | Disposition and evidence |
|---|---|---|
| 1: safety lifecycle | F01, F02, F03, F07, F10 | Corrected stop/persistence ordering, conservative energized-state tracking, supervised SoP disable, closed shutdown admission, and transactional start reservation. 70 targeted/integration tests passed (82.48 s), including seven new regressions. No physical connection. |

Remaining: F04–F06, F08–F09, F11–F18, followed by duplication cleanup where it
reduces demonstrated drift. Physical qualification remains separate from these
software tests; no release or stable-checkout merge is performed by a batch commit.
