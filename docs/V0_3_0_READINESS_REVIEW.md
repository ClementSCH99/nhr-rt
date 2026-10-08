# v0.3.0 roadmap comparison and closeout worklist

**Historical baseline:** this report preserves the October 5 assessment. Current disposition: [audit closed on October 8](V0_3_0_AUDIT_CLOSEOUT.md), candidate `dev` / `eb824d7`.

**Review date:** October 5, 2026  
**Code baseline:** `main`, `bac14f76d305bd91a9e0d693b6a246bd5120ea1a`  
**Scope:** first-stage roadmap/code/evidence comparison. The deep code audit,
corrective changes and release publication are subsequent work.

## Assessment

The M1–M6 feature set is implemented and supported by the current software
suite. No missing nominal milestone feature was identified in this comparison.
The operator considers the implemented features functional and sufficient for
the current bench need. This acceptance is recorded separately from measured
fault-response timing and the retained evidence package.

M6.5 is excluded from Expansion Phase 2 by the operator's October 5 decision:
BMS-requested charge current would require hardware setup changes. It is not a
v0.3.0 blocker and should not be implemented during closeout.

M7 is substantially covered across existing campaigns and routine bench runs.
It should now be treated as consolidation, audit and release preparation.
It is not yet closed: architectural audit, evidence retention, several exact
physical scenarios and publication work remain unresolved. Existing evidence
should be reused before deciding that another physical campaign is needed.

## Method and current verification

- Compared `ROADMAP.md`, the three active guides, archive closeouts, module
  responsibilities, milestone execution paths and named regression tests.
- Reran the complete suite with `.venv32`: **238 passed, 2 skipped in 148.36 s**.
  The skipped tests require explicit hardware opt-in; neither was enabled.
- OneDrive blocked pytest temporary-directory setup/cleanup in `.codex_tmp`.
  The successful run used `C:\.codex-playground\nhr-rt-v030-review\pytest`,
  `-p no:cacheprovider`, dedicated `TEMP`/`TMP` and disabled bytecode writes.
  The interrupted local run is environmental failure, not a regression result.
- Inventoried 29 local directories under
  `C:\nhr-rt-runs\ModuleTests\workflow-runs`: 27 contain `report.json`;
  two do not. Report presence alone is not acceptance.
- Inspected the 27 report summaries and checked every manifest-listed file's
  size and SHA-256 for the four runs in the new-evidence table below.

This is not a completed security, dead-code or duplication audit. The suite
provides named scenario coverage; a green result does not demonstrate coverage
of every failure path. Historical UI visual QA was reviewed, not rerun.

## Milestone traceability

| Milestone | Implementation and test anchors | Evidence and remaining work |
|---|---|---|
| M1: service authority | `service.py`, `instrument.py`; versioned/legacy route, observer ownership, primitive rejection and shutdown tests in `test_service.py` | Implemented; M1–M4 campaign accepted within its archived configuration. Reassess compatibility and authority boundaries in the audit. |
| M2: registered remote workflows | `workflow_registry.py`, `workflow_runs.py`, `execution.py`, `client.py`; digest/drift, double gates, idempotence, exclusivity, recovery and cleanup in `test_workflow_service.py` | Implemented. Current suite includes a separate 64-bit client against the 32-bit test service. Retain exact release baseline and review interrupted/failed persistence paths. |
| M3: runtime/SSE | `observability.py`, runtime/event routes and client observers; `test_runtime_observability.py` | Implemented; independent viewers, bounded queues, gap counters, EOF and interruptible reconnect covered. Historical physical monitoring accepted within M1–M4 campaign. |
| M4: read-only monitor | `monitor.py`, packaged `monitor_assets`; `test_monitor.py`, `monitor_visual_qa.cjs` | Implemented; local assets and write rejection covered. Historical desktop QA exists. Verify installed wheel contents and final UI state after any audit changes. |
| M5: external interlocks | `external_interlocks.py`, service/controller stop routing; `test_external_interlocks.py` | Implemented. Real BMS voltage-trip evidence found in `99662861`; the earlier status understated this. Exact unsafe-isolation start refusal and external-source-loss physical timing are not established by the reviewed records. |
| M6: dynamic SoP | `dynamic_control.py`, `arm_lease.py`, `routines.py`, `sequences.py`; SoP service tests | Implemented; reduction/restoration, signed kW, start refusal, CC/CCCV/CP/CSV, stale/low/zero SoP and final rest covered in simulation. Historical physical reductions plus new successful zero-SoP final-rest evidence. General physical 1 Hz tracking remains unqualified. |
| M6.5: BMS current request | Shared numeric-source infrastructure exists; the requested-charge-current stage is not implemented | Explicitly outside this phase. No closeout task. |
| M7: integrated acceptance/release | Cross-process tests, regression suite, prior campaigns, new bench reports | Substantial reused acceptance inputs. Complete the audit, evidence disposition, packaging check, release documentation and separately authorized publication. |

The architectural ownership map matches the intended nominal boundaries:
service-owned hardware and acquisition, workflow-owned lifecycle, facade-owned
backend access, external decoded data supplied through the public API, and a
read-only monitor. This observation does not establish that every call site,
thread and exceptional path obeys those boundaries; that is an audit task.

## New physical evidence missing from the living index

All four runs use physical NHR `DC PM 1`, serial `79503`. Files remain local;
verification here does not mean that a portable release archive already exists.

| Run | Result actually supported | Integrity check |
|---|---|---|
| `99662861-3026-470b-8c6f-383d81a98e78`, September 18 | `mod-dch-3c-v1`: BMS `MinCellVolt = 2.7490234375 V` violates the 2.75 V minimum. Latched `external_interlock` stop; `stopped`; no emergency fallback; output/watchdog off and zeroed disabled channels after reconnect. | 5 entries, 5 unique files; all sizes/hashes match. |
| `04a9a315-1217-488b-8b85-29fcd428b5ea`, October 1 | `mod-dch-3c-v1`: normal BMS low-cell termination followed by a completed 1,800 s rest; `passed`, final safe state verified. | 6 entries, 6 unique files; all sizes/hashes match. |
| `7e0848f0-05eb-4b71-9d7b-4c55fe3fc91f`, September 28 | `mod-orca-duty-v1`: two CSV stages reach `profile_end`, third stage reaches a normal condition, final rest completes; `passed`, final safe state verified. | 11 entries, 9 unique files; all match. Same dynamic CSV is listed once per referencing stage. |
| `17edf1e4-4363-469c-a497-484c733b4745`, October 5 | `mod-orca-duty-sop-v1`: first two CSV stages complete; third stops when fresh `MaxDischargePower` becomes zero; disabled output is recorded, final rest completes in 1,800.281 s, run remains `stopped`; no emergency fallback; safe state verified after reconnect. | 11 entries, 9 unique files; all match. |

For `17edf1e4`, the zero snapshot timestamp is 11:16:19.931408, terminal-rest
request is 11:16:20.620750, and output-disabled event is 11:16:20.643398
(America/Toronto). These are source/software timestamps for one run, not an
independent electrical response-time measurement or a universal 1 Hz guarantee.
Its 48 applied-limit events include no positive SoP reduction below the approved
ceiling; it proves the zero-SoP stop/rest path, not positive-ceiling tracking.

Useful retained identities:

| Run | Bundle digest | `session-evidence.json` SHA-256 |
|---|---|---|
| `99662861` | `sha256:96dc906cf5981d19ff792f9afc0e98d4361e806ad632810fdaf2af11ca8b1ebb` | `9e62cdce7ff2841c9cb51003b14da726d67d54c877bd51e0ae9fcb89296819ee` |
| `04a9a315` | `sha256:6cea689e28a05853137b88f11b80e13c75698cbd60908f285823ac22828e287c` | `170691dac5920580a0e1555b11f5a87a1619db4016fea1c7fae87e98aa63d531` |
| `7e0848f0` | `sha256:1fc78c9ece393f97a6c6f40d427b73be424c702c1c4a1c1ba0f16dc0d59bf3ff` | `682bd02f6c35580b4d49c6f9ff00d97f726871725920669efcfc07dcef93b8d5` |
| `17edf1e4` | `sha256:2fd8600e246fd4fbfd03759f7372e045c9a8cf8f575ab4e678ae2ea907ec31e5` | `d67ec9d74ecbe0b592072bda8728752153e750068fd54e77c6a4080a9520b374` |

These reports preserve profiles, digests and hardware identity, but do not name
the exact software Git commit that produced each run. Reconstruct revision
provenance where possible; explicitly label it unknown where it cannot be
established. Do not assign today's commit to older runs by inference.

## Differences and documentation debt

1. M5's September status still describes real CAN/BMS and physical trips as
   future work, despite retained September 18 voltage-trip evidence. M7's
   proposed sequence should account for accepted existing tests.
2. The October 2 SoP description predates October 5's completed zero-SoP final
   rest. The positive-below-minimum path and rapid-fall tracking remain distinct
   scenarios; the zero test does not close all of them.
3. The original roadmap does not enumerate several delivered extensions:
   renewable service-owned arm leases, identity-bound capability manifests,
   ordered NHR/BMS normal terminations, operator early-stage completion,
   finalized per-run recording, post-sequence rest, and refined duration/CSV-end
   semantics. These are documented in the architecture/operator guides and
   tested; they belong in v0.3.0's delivered scope and release notes.
4. M5's snapshot prose says SI values, while the implemented M6 contract accepts
   explicitly declared signed kW. Clarify that the publisher supplies agreed
   units and SoP normalizes its declared source units; general interlock
   comparisons do not automatically convert units.
5. Archive policy and actual retention differ: the archive index describes raw
   evidence assets, but M1–M4 closeout explicitly removed raw runs and retained
   narratives. Record this accepted historical retention limit; do not imply
   those deleted files are still available. Later raw runs are local and need
   an intentional portable retention decision.
6. Package metadata remains `0.2.0`; service HTTP banner is `0.2`. This is
   expected before publication, but both need review during release preparation.
   No v0.3.0 changelog/release-note artifact was found in tracked files.

## M7 residual physical scope

| Original requirement | Current disposition |
|---|---|
| Remote preflight, approved 64-bit launch, monitoring and independent safe-state check | Covered within M1–M4 archived campaign; later runs add nominal charge/discharge/profile evidence. |
| Voltage or temperature interlock trip | Voltage case found and integrity-checked; do not claim temperature sensor-chain qualification from it. |
| Measurable SoP reduction | Earlier charge/discharge runs record reductions and safe final state, but ended on faults. Retain as partial evidence alongside corrected-path evidence. |
| SoP terminal rest | Zero-SoP physical path now demonstrated through complete rest. Positive low-cycle and stale-source paths retain simulator evidence. |
| Unsafe isolation permissive blocks start | Software boolean/permissive coverage exists. No matching physical isolation case identified in reviewed evidence; current BMS profiles have voltage/temperature rules. Determine whether this requirement applies to the release setup or is explicitly deferred. |
| External heartbeat loss and bounded emergency fallback | Simulated external-source-loss/fallback coverage and historical service-loss/watchdog evidence exist. Service loss is a different trigger from BMS publisher loss; a matching physical external-source-loss case was not identified. |
| General physical SoP cadence/rapid-fall performance | No independent bound demonstrated. Keep as an explicit limitation unless a separately reviewed timing test is required. |

Missing evidence is not automatically a missing feature or an instruction to
energize the bench. Close each row by locating evidence, defining a focused
approved test, or recording an explicit accepted scope limitation. Do not
silently mark the original requirement passed or erase it.

## Ordered worklist before publication

1. **Deep audit.** Trace all safety/ownership and error paths; reproduce suspected
   defects with focused software fault injection; rank confirmed findings.
2. **Correct and simplify.** Fix confirmed defects, then remove proven dead code
   and consolidate genuine duplication with regression protection. Public API,
   CLI entry points and compatibility helpers require consumer checks before
   removal; low reference counts do not establish that they are unused.
3. **Close evidence scope.** Agree dispositions for the residual M7 rows, retain
   selected inputs/reports/CSVs/manifests, archive checksums and operator
   acceptance, and preserve failures that explain subsequent fixes.
4. **Validate the final candidate.** Rerun software/cross-process regression
   after corrections; inspect a built wheel and its monitor assets; smoke-test
   public imports and CLI installation in the intended 32/64-bit environments.
   Refresh visual QA if monitor behavior changes.
5. **Prepare release.** Reconcile roadmap/validation/operating docs, publishable
   limitations and release notes; update version metadata; review artifact and
   evidence provenance. Obtain the separately required authorization for
   commit, tag, push and release publication.

## Audit priorities identified by this comparison

These are investigation targets, not confirmed bugs from a completed audit:

- **Stop deadlines and IVI stalls:** facade `_call()` waits on `future.result()`
  without a timeout; controlled and emergency calls use the same worker. Test
  stalled-backend behavior before claiming that a requested emergency fallback
  guarantees a bounded physical stop. Also trace SoP's synchronous disable/rest
  path against the roadmap's delayed-transition fallback requirement.
- **Configuration validation:** finite positive timing values, boolean/numeric
  distinctions, malformed snapshot handling, units and timestamp ordering.
- **Concurrency and persistence:** start/stop/stage-end races, active-to-terminal
  state changes, acquisition failure, atomic writes, disk-full/write failures,
  recovery and manifest/report agreement.
- **Acquisition isolation:** callbacks and sink writes execute synchronously in
  the acquisition loop. Reconcile actual blocking/error behavior with the
  architectural sink-isolation claim and reviewed hardware watchdog behavior.
- **Local HTTP boundary:** request size/read deadlines, thread growth,
  localhost browser-origin assumptions, IPv4/IPv6 behavior and route authority.
- **Cohesion and duplication:** termination logic in `WaitStep` and
  `DynamicProfileStep`, repeated final-safe-state checks, directional-counter
  accumulation, profile compatibility paths, and UI-owned lifecycle logic.
  Preserve behavior before moving responsibilities.

Completion of this comparison does not certify the codebase free of defects or
authorize V0.3.0 publication. It establishes the concrete scope for the next
audit and closeout stages.
