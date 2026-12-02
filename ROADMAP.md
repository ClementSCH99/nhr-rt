# NHR Remote Testing roadmap

- **Active phase** · Phase 3
- **Current release** · v0.3.0
- **Target release** · v0.4.0

Version 0.4.0 aims to let an operator prepare, monitor and complete a test on one
cycler from a local web interface, then retrieve the source files and, for a
combined test, the merged CSV. The [Phase 3 contract](docs/PHASE_3_CONTRACT.md)
defines the requirements and acceptance criteria. Each milestone has a
demonstrable outcome and can be implemented in a dedicated thread.

| Milestone | Outcome | Dependencies |
| --- | --- | --- |
| M0 · Architecture and acceptance scenarios | Reviewed process interfaces, data decisions and test scenarios · Complete | Roadmap review |
| M1 · Bench access | One entry point for CAN-only, NHR-only and combined operation · Complete | M0 |
| M2 · Live monitoring, plots and SoP | Measurements, freshness and selected signals on a common timeline | M1 |
| M3 · Captures | Independent captures and coordinated startup with recovery from partial failure | M1 |
| M4 · Profiles and workflow | Preview, preflight, start, resume and stop an approved workflow | M1, plus M3 for the combined test |
| M5 · Session folder and merge | Test record, sources and merged CSV available after a test | M3 and M4 |
| M6 · Operator testing and refactoring | End-to-end operator trial and verified improvements | M2 through M5 |
| M7 · Validation and release | Verified version pair and v0.4.0 publication after evidence review | M6 |

## M0 · Architecture and acceptance scenarios

**Status · Complete (2026-12-02).** The
[M0 decision record](docs/PHASE_3_M0_ARCHITECTURE.md) pins the initial
NHR-RT/CAN-PY revisions and records the interface inventory, state
transitions, operator flow, acceptance scenarios and supervised bench scope.

**Architecture.** Host a separate 64-bit operator app in NHR-RT. It
starts or attaches to independent engine processes and owns the operator
session record. CAN-PY owns acquisition, BMS publication and CAN evidence.
The 32-bit NHR-RT service owns the cycler, workflow control, bench protections
and NHR evidence. Each engine owns its capture lifecycle and manifests.

**Post-processing.** Confirmed on 2026-12-02. The automatic workflow merge uses
the exact run's NHR session recording and the linked closed CAN capture.
A pair of finalized manual captures supports an on-demand CSV and access to
the originals. M5 adds offline source resolution for archived evidence.

**Verification.** Reviewed the available interfaces and the design for
success, partial capture start, ambiguous responses, reopening and failed
finalization. Engine behavior and bench outcomes are verified in M1-M7.

## M1 · Common entry point and bench access

**Status · Complete (2026-12-02).** The three modes passed in simulation,
and the operator exercised each mode on the physical bench. See the
[bench simulation instructions](examples/bench-simulation/README.md) and
[validation record](docs/VALIDATION.md#phase-3-m1-bench-access--2026-12-02).

**Implementation.** Build the first working view from the common launcher.
Display CAN-PY and NHR-RT availability, the cycler inventory and the selected
cycler's configuration and capabilities. Select one cycler per session and
keep its commands and files associated with that selection while it is active.
Display connection errors, incompatible versions and unavailable capabilities.

**Exit verification.** Use the same entry point with simulated sources in
CAN-only mode with NHR stopped, NHR-only mode with CAN stopped, and combined
mode. Check identity and capabilities with two simulated cyclers in the
inventory, then simulate losing one source. Demonstrate correct cycler
selection and basic monitoring of the available source. Review the view
with the operator before adding test controls.

## M2 · Live monitoring, plots and SoP

**Implementation.** Display NHR voltage, current and power, and the last
received value, available unit and freshness of each signal published by
CAN-PY. Add signal selection, zoom, time navigation, cursor readings and a
return to live view. Reuse the NHR snapshot and events. Refresh from a
snapshot after a reconnect or missed events. Bound memory use and plotting
workload.

Measure the browser's effective live refresh under normal bench traffic.
Aim for updates about once per second in the operator view.

When SoP is active, show the direction, the BMS limit used at the DUT, the
requested power setpoint, the applied power setpoint and measured power.
Identify the basis of the displayed limit when SoP is scaled. The
SoP-limiting indicator uses the service's decision and accounts for the
approved ceiling before SoP is applied. Another ceiling may already
constrain the requested power.

**Exit verification.** Replay timestamped CAN and NHR streams at different
rates, with gaps, stale values and reconnection. Check alignment at the
cursor, navigation and return to live view under the load and duration
chosen in M0. In simulation, check charge, discharge, scaling, a binding SoP
limit, a tighter non-SoP ceiling and a lost SoP signal. Have an operator try
the first version of the plots. Repeat the SoP scenario from web-based
workflow launch in M6 and M7.

## M3 · Independent and coordinated captures

**Implementation.** Keep monitoring available before and after capture. Each
source exposes start and stop requests, actual state, timestamps, files and
its manifest. A coordinated start tracks the IDs of the captures created by
that request. If only one starts, request its stop, check the result with
the engine and show both outcomes. Report an unconfirmed stop explicitly.
Any pre-existing capture remains under independent operator control. The
engines handle file rotation and workflow evidence closure.

**Exit verification.** In each independent mode, monitor, start a capture,
stop it and open the original files and manifest. Exercise a successful
coordinated start, failure on either side, an unconfirmed stop, a late
response, a repeated request and a pre-existing capture. Check which
captures actually started and stopped by ID. Start a simulated workflow
using the existing NHR-RT client during a manual NHR capture, then compare
both sets of files and manifests after stopping in either order. Verify that
stopping CAN capture leaves BMS publication active during the run.

## M4 · Profile preview and workflow control

**Implementation.** List approved profiles for the selected cycler. Bind the
preview to the same profile ID and digest used for preflight and start.
Show the step order, setpoints and units, termination conditions, thresholds
and CSV profile curve. Reuse the registry data and NHR-RT's interpretation
of the profile.

Connect preflight and its blockers, explicit start confirmation, current-step
monitoring and the stop control for the run or sequence. After reopening
the interface, recover the same run from the service state and the session's
stored link. Display the stop request, terminal result and final cycler
verification separately. Early completion of the active step is desirable
if the existing NHR-RT commands preserve step identity, engine priorities
and the operator audit trail. Decide at the milestone review.

**Exit verification.** Compare static and CSV profile previews with their
approved bundles. Verify rejection of a modified bundle and display of
preflight blockers. With simulated CAN, start capture before preflight,
confirm start once, close and reopen the browser, recover the same run and
stop it. Exercise an ambiguous start response, a repeated stop and failed or
unknown final verification. If early step completion is included, check
the audit trail and a race with sequence stop or a step transition.

## M5 · Session folder and merge

**Implementation.** Link the DUT, cycler, exact profile and digest, IDs,
result, source files and manifests in the session record. Record the
merge option at launch. When enabled, wait for the exact sources to
finalize, including CAN capture closure if it is still running. Add a
post-test merge action. Reuse CAN-PY's merge engine and its rules for scope, UTC overlap,
freshness, signs and units. Use the exact run's session recording by default.
Allow on-demand merge of a finalized manual capture pair. Support post-test
workflow merging from verified archived evidence with the NHR service
stopped. Keep the CSV and its report as derived files. Show waiting, running,
success and error states.

**Exit verification.** Check both orders of finalization and reopening the
interface before the last file is available. Verify automatic generation
with the option enabled and on-demand generation with it disabled. Compare
a reference session-scope dataset with the existing CAN-PY tool's result.
Verify a manual-pair merge and a workflow merge with the NHR service stopped.
Exercise a stopped run with finalized evidence, an unfinalized recording, an
inconsistent manifest, no overlap and a retry after failure. Check linkage
to the exact run and access to the originals in each case.

## M6 · Operator testing, refactoring and iteration

**First pass.** Have an operator work through the full simulated test, from
selecting the bench to opening the merged CSV. Ask them to recover an active
run and request a stop, then recover the files after a capture or merge
failure. Observe hesitation, hard-to-read information and unnecessary
navigation.

**Second pass.** Address the priorities identified in the trial. Revisit
signal selection, SoP readability, the cursor and time navigation, and how
the interface surfaces preflight, stop and files. Consolidate adapters, state
transitions and duplicated components where integration exposed a need.
Repeat the scenarios on the revised version and record validated improvements
and deferred work.

**Exit verification.** All five contract scenarios pass with the revised
interface in simulation, with screenshots and files as evidence. The
operator validates the essential workflows on the intended bench display.
Resolve blocking issues. Use the iterations to refine layout, labels and
plot interactions. Changes to ownership, safety rules, required data or
acceptance criteria require review of the contract and affected scenarios.

## M7 · Integrated validation and v0.4.0 release

**Software and packaging.** Run both repositories' test suites and the
cross-repository simulation scenarios against identified versions. Install
the candidate packages in isolated Windows 32-bit and 64-bit environments.
Check the entry point and local web assets, then repeat the operator flows
from that installation. Retain the versions, configuration, results and
evidence. Document startup, recovery, stop and file retrieval.

**Supervised bench test.** Demonstrate independent operation and the
combined test on one cycler with a configuration, DUT and profile approved
for the tests. For the combined test, start CAN capture before preflight,
observe SoP, close and reopen the interface during the run, request a stop,
check the final result and retrieve the evidence and CSV. Inject faults in
simulation. Any bench fault injection requires explicit approval for the
scenario. Record the scope and limits of the tests, including any
unavailable verification.

| Contract acceptance criterion | Validated in | Candidate evidence |
| --- | --- | --- |
| Independent operation | M1, M2, M3 | Live view and source files from the same entry point in CAN-only and NHR-only modes |
| Combined test | M2, M3, M4 | CAN capture before preflight, run ID, SoP display and NHR measurements |
| Partial coordinated capture start | M3 | Final states of both sources, ID of the capture stopped and workflow evidence lifecycle |
| Recovery and stop | M4 | Same run ID after reopening, stop request, terminal result and cycler verification |
| Post-processing | M5 | Session record, originals, manifests, workflow CSVs produced automatically and on demand, and manual-pair CSV produced on demand |

**Exit verification.** Record the observed result for each criterion and the
tested CAN-PY and NHR-RT version pair. Verify that the publication artifacts
match the validated candidate and obtain release approval. Repeat affected
checks on any corrected candidate before publication.

## Starting implementation

Continue with M2 using the baseline from M0 and the operator feedback from M1.
For each milestone's implementation thread, carry forward its goal, the
agreed interfaces and the expected demonstration. Record the observed
result, evidence and decisions that carry into later milestones. Revisit
the v1.0.0 direction at the start of that phase.
