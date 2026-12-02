# Validation record

This is the single living index for validation status, future validation and
historical evidence. A result applies only to the exact software revision,
instrument, DUT, profile and conditions named by its evidence. `PASS` in one
row never authorizes another physical run.

## Phase 3 M1 bench access — 2026-12-02

Tested the M1 working tree based on NHR-RT `97a8ba2` (package metadata
`0.3.0`) with CAN-PY `e49c6e19679547815d27296975fca104dabbd3c0`
(`0.1.0`). The Edge acceptance run used the 64-bit launcher, a separate
64-bit virtual CAN worker with the [fixture DBC](../examples/bench-simulation/bench.dbc),
and the 32-bit NHR service with two simulators at 5 and 10 Hz.

| Check | Observed result |
| --- | --- |
| CAN only | With NHR stopped, the worker decoded PackVoltage and PackCurrent and the bench displayed their values and units. |
| NHR only | With CAN stopped, the bench listed both cyclers and showed their distinct rates. Connecting sim-2 displayed voltage, current, power and effective capabilities. Sim-1 stayed disconnected. |
| Combined and source loss | Both feeds appeared under the same session. Reloading preserved the session ID and selected cycler. Terminating the CAN simulator removed its samples while sim-2 continued updating. |
| Compatibility | A listener reporting CAN snapshot contract 7.0 was flagged as incompatible and left running. Automated tests also checked an absent capability, same-origin access and restoration from the session record. |
| Software regression | 291 tests passed with the 32-bit interpreter. The two hardware-gated tests were skipped. The browser run loaded the local assets from the staged 0.3.0 wheel. |

The [simulation procedure](../examples/bench-simulation/README.md) is ready
for the operator view review.

**Operator observation at the bench (2026-12-02).** The operator reported
live feedback in CAN-only, NHR-only and combined modes with a CANtact
adapter and the IVI service for nhr-79503. The local observation folder
contains three closed operator session records and one NHR surveillance
CSV. The NHR-only record confirms the cycler connection about 4.6 seconds
after the request. The operator saw an earlier UI timeout and reported
aborted HTTP response writes in the CAN and NHR consoles. The connection
response handling was corrected and checked with a simulated lost reply.
The operator also requested a steadier refresh and a later UI review.
This observation covered M1 bench access. Physical workflow execution,
capture, merge and final-state verification have their own acceptance
scenarios.

**M1 closeout (2026-12-02).** The final 32-bit software regression run
passed 294 tests with 2 hardware-gated skips. Edge replayed all three
modes with the pinned CAN-PY simulator and two NHR cyclers. The session
survived a reload, the NHR acquisition path belonged to the selected
cycler, and NHR values continued after CAN was stopped. The wheel
contained both new console entry points, the existing monitor entry
point and all bench web assets. The revised response-timeout handling
was verified in simulation. A physical retest of that correction remains
part of later bench validation.

## Current status — 2026-10-15

The [audit closeout](../archives/audit/v0.3.0/V0_3_0_AUDIT_CLOSEOUT.md) closes F01–F18 within the
documented release scope. The physically accepted code is `eb824d7`; package
0.3.0 is integrated into `main`. The final integrated
software suite: **279 passed, 2 hardware-gated skips in 170.38 s**, including
**41 audit regression cases**; syntax and diff checks passed. No physical
connection was made during package preparation.

All nine minimum physical runs on NHR 79503 / Module P32B613 are accepted for
their defined scopes. Local reviews and unchanged originals are retained in
`approved/v030-validation/ACCEPTANCE.md` and `evidence/`; the closeout lists
every run and the [rechecked integrity snapshot](../archives/audit/v0.3.0/evidence/V0_3_0_CLOSEOUT_EVIDENCE.json).
Eight finalized runs contain 52 matching manifest entries. Watchdog recovery
remains `interrupted`, with independent CAN/operator acceptance and no final
hardware verification persisted by the service.

M1–M6 feature scope, deep audit and minimum physical acceptance are closed;
M6.5 remains excluded. [Cleanup and local evidence archiving](../archives/audit/v0.3.0/V0_3_0_CLEANUP.md)
are complete. Release notes, package installation and Monitor UI checks are
complete. Final integration/release validation is recorded in the
[October 15 session](../archives/validation/2026-10-15-release/README.md), with
[release downloads](https://github.com/ClementSCH99/nhr-rt/releases/tag/v0.3.0). Synthetic input
scope, COM interruption limits, unqualified thermal channel and electrical
timing/maximum-duration limits remain explicit in the closeout. Historical
entries below retain their original baseline and must not override this status.

## Historical status — 2026-10-05

The [v0.3.0 readiness comparison](../archives/audit/v0.3.0/V0_3_0_READINESS_REVIEW.md) maps M1–M6 to
the implementation and tests, records additional checked physical evidence,
and separates residual M7 scope from the upcoming code audit. The complete
32-bit suite was rerun on October 5: **238 passed, 2 hardware-gated skips**.
The operator accepts the implemented features for the current bench need;
M6.5 is explicitly excluded from Phase 2 because it requires hardware changes.

| Capability | Software / simulator | Physical evidence | Status / next gap |
|---|---|---|---|
| Typed facade, acquisition, workflow engine and evidence | Complete regression coverage; latest operator-consolidation baseline was 180 passed, 2 hardware tests skipped | Sessions 2-5 and 2026-08-19 refactor acceptance on NHR 79503 | Accepted within archived scope |
| Service authority and registered remote workflows | Milestones 1-4 plus operator runner covered in separate 32/64-bit processes | Phase 2 Tiers P/N/E on NHR 79503 | Accepted within exact archived configurations |
| Read-only runtime, SSE and monitor | Snapshot, queue-gap, reconnect, UI/error/stale-state and no-write coverage | Observed during Phase 2 campaign | Accepted as read-only; not a safety heartbeat |
| Finalized per-run recording | Normal, stop, failure, write failure, detached observer and repeated-run coverage | Run `434550a0` has a finalized manifest and verified report/CSV hashes | Software accepted; exact physical evidence recorded below |
| External fail-closed interlocks | Snapshot validation, freshness, latching, controlled stop and fallback covered | Run `99662861` records a latched BMS voltage trip and safe final state; exact source-loss/fallback physical qualification remains open | Software accepted; physical voltage-trip evidence checked; other fault scenarios remain bounded by their evidence |
| Multiple normal stage terminations | Ordered NHR/BMS conditions, critical-interlock precedence, measured rest and finalized service evidence covered in simulation | Run `434550a0` ended its active stage on `MinCellVolt` | Software accepted; exact threshold and DUT scope below |
| CAN-PY public integration | 64-bit publisher, retry/idempotence, capability discovery and lifecycle contract covered | Real decoded BMS values reached NHR-RT; no combined CAN/NHR physical evidence reviewed here | Boundary exercised; end-to-end integration open |
| Dynamic SoP envelope | On `main` at `a3a0aa1`; 238 tests passed, 2 hardware-gated skips | Earlier reductions plus run `17edf1e4`: zero SoP, completed final rest and safe state after reconnect | Supervised behavior observed; general timing and remaining physical scenarios unqualified |
| v0.3.0 integrated release | Current regression green; deep audit pending | Substantial acceptance inputs across campaigns and bench runs | M7 consolidation, audit and release preparation; publication gate open |

The two routinely skipped tests are hardware-gated. A software suite reported
as green means they stayed skipped unless a specific physical record states
otherwise.

The 2026-09-14 documentation consolidation was revalidated with **181 passed,
2 skipped** in the 32-bit project environment. It added no new physical
evidence.

On 2026-10-01, the M6 development branch was advanced to `6365e57` and the
integrated checkout passed **217 tests, 11 skipped** with `.venv32` and
`-p no:cacheprovider`. One earlier full run had a transient Windows socket
abort in the existing oversized-HTTP-body test; that test passed in isolation
and the complete rerun passed. OneDrive blocked the repository-local test
directory, so pytest used the dedicated
`C:\.codex-playground\nhr-rt-m6-compat\.codex_tmp` basetemp. The integrated
suite includes a CSV-point/SoP update test with arm-lease authority enabled.
This is software/simulator evidence only; no CAN/BMS or physical NHR SoP run
was performed.

The signed-kW SoP follow-up on 2026-10-01 passed **229 tests, 2 skipped** in
`.venv32`. Focused service tests verify negative charge kW and positive
discharge kW are normalized to positive watts, while a wrong-sign charge value
is rejected before output can start. The local `cc_mod_3C_SOP.json` passes
`nhr9300-bundle inspect --hardware` after its operating power channel and
same-signal `batteryVoltage` interlock were corrected. This does not establish
real BMS scaling, physical 1 Hz response or DUT approval. Its hardware registry
entry is prepared with the matching digest and `approved: false`; it is not
selectable for a physical run until separately approved and reloaded.

On 2026-10-02, `a3a0aa1` was fast-forwarded from `dev` to `main` and
`origin/main`. The complete 32-bit suite passed **238 tests, 2 hardware-gated
skips** from the `main` checkout. No approved workflow JSON or registry entry
changed in that commit.

### M6 supervised bench observations — 2026-10-02

The following reports are under
`C:\nhr-rt-runs\ModuleTests\workflow-runs\<run_id>` on the test host. All use
NHR resource `DC PM 1`. The two discharge runs use workflow
`mod-dch-3c-sop-v1` and bundle digest
`sha256:ba3b1e97f5b74b8d3e727c78dcd2bfa9b07b36a7aa9318e2283a4642d4a1ff6c`.
The operator reports observing SoP limiting in additional supervised tests;
only the run IDs below were checked for this record.

| Run ID | Observed behavior | Outcome and limit of evidence |
|---|---|---|
| `18700921-2096-4ebd-ac2c-b425643f66e7` | Charge workflow `full-cha-sop-mod-v1` recorded 19 SoP reductions below its 3.5 kW approved ceiling; applied values reached 2.3125 kW. | This earlier run ended `failed` on arm-lease expiration; final safe state was verified. It demonstrates physical charge-limit updates, not a completed charge workflow. |
| `50890ea5-9ab1-478a-bc17-571cdb717fc6` | `MaxDischargePower` reduced the applied NHR power ceiling below the 20 kW approved stage ceiling in 25 recorded updates, down to 62.5 W. Two low 1 Hz cycles requested terminal rest. | This earlier run ended `failed` because the NHR disabled-state readback was `OFF` rather than the then-required `STANDBY`; final safe state was verified. It demonstrates physical setpoint limiting, not a successful final-rest transition. |
| `434550a0-1ea1-4a67-a4df-2a5df339c021` | Fresh BMS SoP was 48.56 kW at initial application, so the NHR ceiling stayed at 20 kW. The active stage ended normally on BMS `MinCellVolt = 2.743 V`; output was disabled and final safe state verified. All six manifest file hashes and sizes were checked. | An operator stop interrupted the planned 1,800 s rest after about 36 s. This run does not test a reduced SoP ceiling, a low-SoP terminal rest or a duration stop. BMS publication became stale after the stop during finalization. |

These observations and the operator's assessment show M6 operating in the
supervised setup named above. They do not independently establish a 1 Hz physical
response bound, rapid-fall tracking, the repaired low-SoP final-rest path on
hardware, or completion of the M7 integrated release protocol.

### Additional evidence checked — 2026-10-05

Review of retained local reports found physical evidence missing from the
October 2 index. The detailed profiles/digests, manifest hashes, scope and
remaining M7 dispositions are in the
[readiness comparison](../archives/audit/v0.3.0/V0_3_0_READINESS_REVIEW.md#new-physical-evidence-missing-from-the-living-index).

- `99662861-3026-470b-8c6f-383d81a98e78` (September 18): a BMS
  `MinCellVolt = 2.7490234375 V` trip latched the external interlock, requested
  controlled stop and ended `stopped` with output/watchdog off and zeroed
  disabled channels after reconnect. All five manifest file sizes/hashes match.
- `04a9a315-1217-488b-8b85-29fcd428b5ea` (October 1): normal BMS stage
  termination followed by a completed 1,800 s rest and verified safe state;
  `passed`. All six manifest entries match.
- `7e0848f0-05eb-4b71-9d7b-4c55fe3fc91f` (September 28): two Orca CSV stages
  reached `profile_end`, a third ended on a normal condition, and the final
  rest completed; `passed`, verified safe state. All 11 entries match
  (nine unique files).
- `17edf1e4-4363-469c-a497-484c733b4745` (October 5): an Orca SoP workflow
  completed two CSV stages, stopped the third on fresh zero discharge SoP,
  completed its 1,800 s final rest and verified the final safe state after
  reconnect. Outcome remained `stopped`; no emergency fallback was used.
  All 11 manifest entries match (nine unique files).

The last run establishes the zero-SoP final-rest path on this setup. It does
not establish positive-low-cycle/stale-SoP physical behavior, positive-ceiling
reduction or a general electrical response-time bound. The September voltage
trip does not qualify a temperature sensor chain or external publisher-loss
fallback. These files remain local; portable release retention and exact
software-revision provenance still require closeout.

The current implementation has passed software, simulator and supervised NHR
tests for read-only acquisition, safety primitives, watchdog loss, CC, CCCV,
constant power, rest, ordered sequences and signed dynamic profiles.

The v0.2.0 refactor was also exercised with the simulator service running under
32-bit Python and `NHRServiceClient` under a separate 64-bit Python process.
Inventory, connect, SSE measurement, acquisition status, absolute CSV path and
disconnect completed successfully.

## Accepted behavior

- Safety-limit write/readback, arm lease, fresh-measurement gate and fail-closed
  interlocks.
- Charge/discharge CC with duration, voltage, capacity and energy termination.
- CCCV transition and current cutoff gated until CV entry.
- CP charge/discharge with duration, voltage, capacity and energy termination.
- Rest with output disabled.
- Global and per-stage CSVs with directional Ah/Wh totals.
- Dynamic zero without contactor cycling and direct charge/discharge transition.
- Cleanup and independent reconnect with output/watchdog disabled.

The active-zero residual documented in [the architecture safety
invariants](ARCHITECTURE.md#safety-invariants) is a known hardware behavior,
not a precise electrical zero guarantee.

## Final refactor acceptance — 2026-08-19

Commit `1a08bc6` was exercised on NHR serial `79503` with an approved five-stage
workflow: CCCV charge, rest, CP discharge, rest and signed power CSV. All stages
passed. CCCV stopped at 4.4950 A after CV activation, CP stopped at 88.7995 V,
and the dynamic profile reached its end. The global acquisition contains 1,226
samples over 122.578 s at 9.9988 Hz.

Cleanup and a separate-process reconnect both confirmed output off, watchdog
off, all channels disabled and all setpoint values zero. The operator confirmed
correct behavior with no abnormal observation. At the requested active 0 W
point, the measured residual was 35.3–40.4 W, within the already documented
active-zero behavior.

## Evidence registry

`archives/README.md` records immutable archive names and SHA-256 values. Raw
ZIP files are release assets rather than Git blobs. Historical narrative is
kept in the documentation-history archive so the active guides can describe the
current product without requiring session context.

Hardware tests are never inferred from simulator results. A release is marked
hardware-validated only after the exact approved profile, report, CSVs and final
safe-state evidence have been archived.

## Milestone 1 software validation — 2026-08-20

The service-authority implementation was validated without physical hardware.
The focused service/public-API selection passed 15 tests. The complete software
suite then passed 87 tests with the two hardware tests skipped.

The simulator coverage includes versioned and legacy read-route compatibility,
independent observer detach, persistence of service-owned acquisition after a
routine, primitive-control rejection for a physical-backend configuration, and
shutdown readback with output and watchdog disabled. This evidence does not
validate a physical shutdown delay, IVI behavior or an energizing workflow.

## Milestone 2 software validation — 2026-08-20

The approved-workflow service implementation was validated without physical
hardware. Focused tests cover immutable JSON/CSV bundle digests, registry drift,
remote-control policy, the two physical-start gates without connecting IVI,
preflight, asynchronous start, request idempotence, one-run exclusivity,
progress, run-owned CSV evidence, idempotent cooperative stop, forced failure,
interrupted-manifest recovery and graceful service shutdown.

A separate 64-bit Python 3.12 process completed preflight, start, polling and a
simulated workflow against the service test process running under 32-bit Python.
The complete software suite passed 98 tests with the two hardware tests skipped.

No physical workflow, fallback timeout, IVI reconnect or hardware shutdown
behavior was validated for Milestone 2. Physical execution remains disabled
unless a local registry, per-instrument remote enable, per-run acknowledgement
and explicitly approved controlled-stop timeout are all present.

## Milestone 3 software validation — 2026-08-21

Runtime observability was validated without physical hardware. Eight focused
tests cover the disconnected read-only snapshot, live consolidated measurement
and evidence state, acquisition-error alerts, independent SSE viewers, bounded
slow-viewer queues with explicit dropped-event counts, publication-error
isolation, bounded broker shutdown and HTTP SSE EOF during service shutdown.

The final complete software suite passed 106 tests with the two hardware tests
skipped. Existing service-authority, workflow-registry, separate-process M2 and
simulator safety regressions remained green. Python compilation and Git diff
whitespace checks also passed.

This evidence does not validate IVI timing, physical NHR behavior, real 32/64-bit
Milestone 3 viewer deployment, external CAN/BMS sources or dynamic SoP limits.
The external-source and dynamic-limit snapshot positions intentionally report
`not_configured` until Milestones 5 and 6 implement and validate them.

## Milestone 4 software validation — 2026-08-21

The separate read-only web monitor was validated without physical hardware.
Fifteen focused tests cover locally packaged assets, the read-only display
configuration, transparent runtime fixtures, rejection of every supported HTTP
write method, visible service failure, opening/refreshing/closing without a
simulator state change, bounded configuration and localhost-only service URLs.

The final complete software suite passed 121 tests with the two hardware tests
skipped. An earlier complete run had one intermittent failure in the existing
Milestone 2 separate-64-bit-process workflow test; it passed immediately in
isolation and passed again in the final complete run. Python 3.12 64-bit also
imported the monitor, loaded its packaged assets and bound a localhost server
without IVI or third-party monitor dependencies.

Desktop visual QA at 1440 x 900 covered:

- disconnected/unavailable values without converting API `null` counters to
  zero;
- live simulator values, fresh measurement status, 5 Hz acquisition and the
  bounded trend buffer;
- stale measurement, stale interlock, enabled output, acquisition error and
  static power ceilings from an API fixture;
- service loss with the link marked unavailable, retained values labelled as
  retained and measurement freshness changed to unknown;
- absence of buttons, forms, inputs, selectors or other control affordances.

The browser used only assets served from localhost. This software evidence does
not validate physical NHR behavior, IVI timing, energized-test interference,
external safety heartbeat handling or a dynamic SoP ceiling. Those remain
future supervised M5 validation and Milestone 6 implementation items.

## Expansion Phase 2 physical validation — 2026-08-25 to 2026-08-27

Milestones 1–4 completed the planned simulator and supervised physical campaign
on NHR serial `79503` (`DC PM 1`). T0, A1–A6, B1–B5, C0–C6 and Z1 received
final `PASS` dispositions. The campaign covered independent observers,
primitive-control rejection, runtime/monitor consistency, approved remote
workflow ownership, controlled stop, initiating-client loss, graceful service
shutdown and abrupt service loss with watchdog fallback.

The final Tier E contract was limited to the reviewed 24s2p NMC module and the
approved 5 A charge workflow: 80–100 V, 10 A and 1000 W campaign bounds; 60 s
charge followed by 10 s `rest`; and a 10 s controlled-stop/watchdog bound. The
operator independently confirmed the final safe state: output and watchdog off,
channels disabled, V/I/P setpoints zero, state `OFF`, no displayed fault and no
physical anomaly.

This acceptance does not cover discharge, another DUT or profile, unattended
operation, external CAN/BMS fail-closed interlocks, dynamic SoP limiting or a
general product release. The closeout archive is indexed in
`archives/validation/2026-08-25-phase2/README.md`. Raw generated runs and
local approved profiles were deliberately removed after the Markdown evidence
was archived.

## Milestone 5 software validation — 2026-09-09

External fail-closed interlocks were implemented and validated without CAN or
physical hardware. Thirteen focused tests cover finite numeric and boolean
rules, strict snapshots, missing/unhealthy/stale/out-of-order data, runtime
latching with exact triggering-snapshot evidence, safe-permissive stability,
bounded emergency fallback, bounded request/source/signal cardinality, a
stable SSE payload, strict stop/error classification, API publication,
pre-start refusal, runtime heartbeat loss, runtime voltage trip, controlled
cleanup and durable stop evidence. The timing-sensitive M5 group passed twice
consecutively after both the acquisition and routine detection paths were
routed through the same workflow controller.

The final post-audit complete software suite passed 141 tests with the two
hardware tests skipped. Python compilation and `git diff --check` also passed.
One earlier complete run encountered the existing intermittent Windows monitor socket
failure (`WinError 10053`); that test passed in the focused rerun and in the
final complete suite.

This evidence proves the service/simulator contract only. It does not validate
a real CAN transport, DBC/signal identity, timestamp accuracy, publication
cadence, units, sensor wiring or placement, reviewed battery thresholds,
physical NHR controlled-stop time, emergency fallback time, or final physical
safe state. No hardware command, energization, commit or push was performed.

The exact snapshot/rule contract and operator boundaries are consolidated in
the external-snapshot section of [the operating guide](HOW_TO_OPERATE_NHR_RT.md).

## CAN-PY integration readiness — 2026-09-10

Six software-only integration blocks hardened idempotent snapshot retry,
published compatibility metadata and stable error codes, added a synchronous
single-owner snapshot publisher, supplied a reference JSON Lines producer, and
defined the CAN-PY ownership/lifecycle contract. No CAN-PY file was modified.

Focused acceptance covers identical and conflicting retries, ambiguous
transport recovery, API-rejection resynchronization, publisher restart,
contract discovery, bounded SSE queues/EOF and the interruptible default
reconnect backoff (`0.5, 1, 2, 5` seconds, capped at 5 seconds). A separate
Python 3.12 64-bit process loaded the dependency-free public client without
`comtypes`, verified the external-snapshot 1.0 contract and published a snapshot
through the 32-bit simulator service.

The final complete software suite passed 148 tests with two hardware tests
skipped. Compilation of `src`, `tests` and `examples`, public-import checks,
documentation-link checks and `git diff --check` passed. One grouped run saw
the known intermittent Windows socket `WinError 10053` on the oversized-body
test; that test then passed three consecutive isolated runs and the final suite.

This validates the NHR-RT integration boundary, not real CAN traffic, DBC or
signal identity, sensor timestamps/units, production cadence, physical stop
timing, dynamic SoP or safe state on hardware. Those remain separate CAN-PY,
M6 and supervised physical-validation responsibilities.

## Operator consolidation — 2026-09-14

The finalized-session recording, guided operator console, monitor improvements
and non-approved example catalogue were validated without physical hardware.
The complete 32-bit suite passed 180 tests with two hardware tests skipped.
Compilation and whitespace checks passed, and the entry point was exercised
from 64-bit Python.

The integrated simulator path covered service and monitor process launch,
preflight, start, guided stop, session finalization and continued surveillance.
Tests also covered finalization after normal completion, repeated stop, failure,
write failure, detached observers, second runs, bundle drift, port conflicts,
wrong-service attachment and recovery of an uncertain start with the same
idempotence key. Visual fixtures covered missing, constant and interrupted
trends, a latched interlock, finalization and service loss.

This did not validate operator usability on the actual bench, emergency-stop or
inhibit contacts, IVI behavior, a physical profile, CAN-PY merge behavior or a
physical final safe state. The subsequent evidence-recovery hardening is
covered by repository regression tests but has not received a separate physical
campaign.

## Operator lifecycle and evidence organization — 2026-09-15

Software/simulator regression coverage now includes early rejection of an
instrument ID absent from the selected configuration, run/preflight CSV
placement under labeled measurement directories, a canonical finalized
`session.csv`, optional bounded post-sequence relaxation, and acknowledged
localhost service shutdown. The HMI fixture verifies value/condition/age
presentation without numeric margin while retaining latched trigger evidence.

The controlled-shutdown tests exercise simulator process and API behavior only.
They do not establish physical IVI shutdown timing, contactor state or DUT
isolation; those remain supervised physical-validation responsibilities.

## Normal stage termination versus critical interlock — 2026-09-22

Software and simulator tests cover an ordered list of stage termination
conditions, including NHR capacity and fresh BMS voltage or temperature.
They verify that the first met condition is recorded with its exact external
snapshot provenance, that a passing stage continues into a measured rest, and
that an extreme interlock takes precedence over normal termination. A
service-level test covers preflight, a normal BMS-triggered stage end, rest and
finalized run recording. Profile validation requires a strictly more extreme
runtime interlock on the same source, signal and unit for every external
termination. These tests do not qualify example thresholds, CAN decoding,
physical response time or a DUT-specific profile.

The complete 32-bit software suite on 2026-09-22 passed with **198 passed,
2 hardware-gated skips**. All eight unapproved workflow examples passed JSON
parsing and profile-schema validation with approval flags overridden in memory
only; no example was approved or physically executed.

## Current and planned validation

### Milestone 6 — dynamic SoP envelope

An approved workflow opts into a 1 Hz SoP operating control. The applied power
channel is the minimum of the active stage request, workflow maximum, approved
NHR safety limit and fresh directional BMS SoP. Approved NHR safety limits are
never rewritten. The shared external numeric reader can serve later BMS-based
charge stages without giving the BMS direct instrument authority.

The completed software acceptance checks cover:

- rising, falling, missing, invalid and stale SoP in the simulator;
- applied setpoints never exceeding workflow, hardware or external ceilings;
- CC, CCCV, CP and dynamic-profile compatibility without relay/state cycling;
- unchanged legacy regulation behavior;
- verified disabled output, approved final rest and durable `stopped` evidence
  when required SoP is unavailable, zero or persistently below its minimum;
- source, requested, approved and applied power values for material changes.

Supervised physical observations are recorded above. Their scope is the exact
reviewed signal mapping, profile, limits, DUT and operator setup; they do not
qualify a general 1 Hz physical response guarantee. A separate timing review
must measure NHR write/readback latency, state/contact behavior and actual
output tracking during a rapidly falling BMS ceiling.

### Milestone 7 — integrated validation and v0.3.0

Software and simulator scope:

1. registry, bundle digest, double gates and primitive-write rejection;
2. run idempotence, exclusivity, stop, restart and evidence recovery;
3. external value, timestamp, sequence, freshness, latching and rule behavior;
4. SoP clamping and regulation-mode compatibility;
5. SSE lifecycle, bounded queues, EOF/reconnect and monitor visual QA;
6. separate 32-bit service and 64-bit client/monitor integration;
7. complete regression suite with environmental cleanup errors reported apart
   from functional failures.

Proposed supervised physical sequence, subject to a new approved protocol:

1. remote preflight without energizing;
2. short reviewed workflow from the 64-bit client;
3. unsafe isolation permissive blocking start;
4. reviewed voltage or temperature trip requesting controlled stop;
5. measurable SoP reduction below approved static limits;
6. heartbeat loss and bounded emergency fallback;
7. simultaneous read-only monitoring without interference;
8. cleanup and independent reconnect confirming output/watchdog off and every
   channel/setpoint disabled or zeroed.

The physical evidence package must retain exact revisions, configurations,
profiles and digests, external snapshots, event chronology, reports, finalized
CSV/manifests, operator observations, deviations and independent final-state
proof. Temperature cannot be accepted until signal identity, aggregation,
units, timestamps, sensor placement and wiring are verified.

Release requires architectural review, explicit approval of every profile,
threshold and timing value, software and supervised evidence, operator
acceptance, archive review, and separate authorization to commit, tag, push and
publish.

## Evidence retention rules

- Keep `docs/VALIDATION.md` as the status/index; do not paste full run logs here.
- Put immutable campaign narratives and closeouts under `archives/<campaign>/`.
- Publish large raw ZIP evidence as a release asset and record its SHA-256 in
  [the archive index](../archives/README.md).
- Retain exact revision, test ID, setup, profile/digest, result, deviations,
  limitations and final safe-state evidence for every physical disposition.
- Preserve failed evidence when it explains a corrected limit, timeout or
  procedure. Remove transient duplicates only after the retained record is
  independently sufficient.


## Audit corrections on dev — 2026-10-06

See [the correction ledger](../archives/audit/v0.3.0/V0_3_0_AUDIT_CORRECTIONS.md) for F01–F18, commit
batches and regression results. The stable `main` checkout and approved local
bench profiles were not changed. M6.5 remains outside Expansion Phase 2.

New tests cover injected evidence failures, uncertain energized state, SoP
disable deadlines, shutdown admission, source latching, numeric/Boolean gates,
immutable bytes, local HTTP admission, acquisition progress, CSV transitions,
observer cancellation, streamed memory use and a fenced backend worker.
These October 6 results are software evidence; hardware tests remained disabled.
The October 8 campaign subsequently closed the minimum physical scenarios
within the scopes listed in the [audit closeout](../archives/audit/v0.3.0/V0_3_0_AUDIT_CLOSEOUT.md).
General driver-loss/physical timing guarantees remain outside that acceptance.
No publication or main merge occurred.


## October 8 cleanup and archive

The [cleanup record](../archives/audit/v0.3.0/V0_3_0_CLEANUP.md) preserves the physically accepted code
while reconciling documentation and temporary-file organization. The
[verified archive](../archives/validation/2026-10-08-v030/README.md) retains
the campaign and independent CAN evidence; all 774 extracted payload hashes
and sizes match. Original evidence remains unchanged. Archive publication is
still pending as a release asset; the ZIP is ignored by Git.


## Package preparation — 2026-10-09

Audit records are archived under `archives/audit/v0.3.0/`; evidence is indexed
by validation session under `archives/validation/`. The October 8 ZIP retains
its original SHA-256 after relocation. Version metadata and service banner
are prepared as 0.3.0; this is not a publication. See [release notes](../CHANGELOG.md)
and the [package validation session](../archives/validation/2026-10-09-package/README.md).

The final wheel was installed and smoke-tested in isolated 32/64-bit venvs,
with all seven CLI help entry points, packaged assets, simulated service HTTP
and Monitor HTTP passing. Edge visual fixtures passed and screenshots were
inspected. The [package session](../archives/validation/2026-10-09-package/README.md)
retains artifact hashes and QA evidence. No physical IVI/CAN connection occurred.


## Final integration and release — 2026-10-15

The user explicitly authorized integration, tag, push and publication. Main was
fast-forwarded from `bac14f7` to the validated candidate; pre-existing main
documentation matched the retained `b8d34d6` baseline and was preserved in
local stash `d57b6ee1421b4c91ccb90a754c3195d918f1346b`. It was not reapplied
over the newer release documentation. Final code remains the accepted
`eb824d7` behavior with the 0.3.0 service banner and packaging metadata.
The [release session](../archives/validation/2026-10-15-release/README.md)
records the integrated suite and final artifact validation. Previous package
hashes and pending-publication statements below are dated historical records.
