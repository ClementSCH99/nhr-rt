# NHR-RT v0.3.0 deep audit

**Historical baseline:** this report preserves the October 5 assessment. Current disposition: [audit closed on October 8](V0_3_0_AUDIT_CLOSEOUT.md), candidate `dev` / `eb824d7`.

**Audit date:** October 5, 2026  
**Production baseline:** `main`, `bac14f76d305bd91a9e0d693b6a246bd5120ea1a`  
**Disposition:** corrections required before release; no production or test source changed during this audit.  
**Phase contract:** M1–M6 implemented; M6.5 excluded by the operator because it requires hardware changes. This audit supports M7 closeout and does not reopen M6.5.

**Historical baseline:** correction dispositions on `dev` are tracked in
[V0_3_0_AUDIT_CORRECTIONS.md](V0_3_0_AUDIT_CORRECTIONS.md); the reproductions below
remain the original pre-correction evidence.

## Assessment

The nominal architecture and implemented features are coherent, but several exceptional paths weaken the intended safety contract. The most consequential defects concern stop orchestration, uncertain energized state, concurrent external snapshots and shutdown admission. They are reproducible on simulators with controlled failure injection even though the existing regression suite passes.

The worklist contains **18 findings: 8 P1, 9 P2 and 1 P3**. Seventeen concern reproduced defects or contract gaps; F17 is a measured resource-growth risk whose eventual out-of-memory impact was not induced. P1 means resolve the defect or explicitly narrow and justify the supported guarantee before release. P2 means fix or document a reasoned release disposition. P3 is a minor interface inconsistency. No physical damage, independent hardware-protection failure or complete browser exploit was demonstrated; no P0 is assigned.

Functional bench acceptance remains useful evidence. It does not exercise these injected disk failures, blocked calls or deterministic thread interleavings. This report therefore does not invalidate the observed nominal campaigns and does not declare v0.3.0 ready.

## Method, retained evidence and limits

- Reviewed the production module/dependency inventory, safety facade and both backends, service routes and lifecycle, registry and immutable bundles, workflow/controller/execution paths, routines/sequences, SoP, arm renewal, external interlocks, acquisition/evidence, clients, operator/diagnostics and monitor assets. The inventory contains 31 Python modules and 11,898 lines. Review depth concentrated on authority, energization, stop, admission, readback and evidence boundaries; this is not a formal proof of every line.
- Reexecuted the complete existing suite using the project's **32-bit `.venv32`** interpreter: **238 passed, 2 skipped in 144.04 s**. The two hardware tests remained explicitly disabled.
- Executed **27 targeted diagnostic probes**, using only simulators, localhost HTTP and a deliberately silent test SSE peer. IVI configuration validation constructed a backend without connecting it. Faults were injected with mocks/events, not by interrupting bench equipment.
- A20 and A21 were reproduced on three executions; the other first 26 probes were reproduced in the final consolidated run. A27 additionally demonstrated the shutdown race through the public HTTP API. A16 disproved a suspected shutdown-thread-join issue.
- Retained the exact diagnostic recipes in [audit probes](evidence/V0_3_0_AUDIT_PROBES.txt) and normalized results in [audit results](evidence/V0_3_0_AUDIT_RESULTS.json). These are audit attachments, not added regression tests. Their private-API injections are tied to the baseline above.
- Temporary output was isolated under `.codex_tmp/deep-audit` and, after OneDrive blocked temporary writes/cleanup, `C:\.codex-playground\nhr-rt-deep-audit`. Bytecode and pytest cache writes were disabled. Temporary execution outputs are not release evidence.

Baseline command:

```powershell
$auditTemp = 'C:\.codex-playground\nhr-rt-deep-audit'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:TEMP = $auditTemp
$env:TMP = $auditTemp
.\.venv32\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp="$auditTemp\pytest-baseline"
```

Replay the diagnostic attachment into a **fresh** dedicated directory so prior persisted requests do not affect observations:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
.\.venv32\Scripts\python.exe archives\audit\v0.3.0\evidence\V0_3_0_AUDIT_PROBES.txt C:\.codex-playground\nhr-rt-deep-audit-replay
# Optional selection, e.g. append A20,A21,A27 to run only those probes.
```

These probes purposely demonstrate current defects; an `observed` result means the diagnostic expectation was reproduced, not that the product passed a safety requirement. The results encode non-finite values as strings to remain strict JSON.

Not performed: physical fault-response timing, actual driver/COM hang recovery, renewed watchdog qualification, browser end-to-end exploitation, dependency vulnerability-feed lookup, installed-wheel validation, new UI visual QA or a long-duration memory exhaustion test. Those limits must remain separate from the measured software findings.

## Findings index

| ID | Priority | Finding | Probe evidence |
|---|---|---|---|
| F01 | P1 | Evidence persistence can prevent the emergency fallback | A02, A03 |
| F02 | P1 | Energized-state bookkeeping becomes falsely safe on partial failure | A09, A10 |
| F03 | P1 | SoP terminal transition has no independent stop deadline | A20 |
| F04 | P1 | Concurrent snapshots can erase an unsafe observation before latching | A21 |
| F05 | P1 | Non-finite numbers cross control and readback boundaries | A04, A07, A11, A13, A19 |
| F06 | P1 | Emergency writes share an unbounded blocked backend worker | A08 |
| F07 | P1 | Shutdown does not close admission; HTTP can reopen the runtime | A18, A27 |
| F08 | P1 | Numeric overflow bypasses external-source fail-closed rejection | A06 |
| F09 | P2 | Truthy strings satisfy some explicit Boolean gates | A05 |
| F10 | P2 | Failed initial persistence leaves a phantom accepted run | A01 |
| F11 | P2 | Frozen bundle bytes and parsed configuration can disagree | A24 |
| F12 | P2 | Local control accepts foreign Origin/Host and simple content type | A15 |
| F13 | P2 | Arm renewal checks control freshness but not acquisition progress | A22 |
| F14 | P2 | CSV state/setpoint metadata can lag the actual transition | A25 |
| F15 | P2 | Closing a managed SSE observer does not interrupt a silent read | A17 |
| F16 | P2 | Generic interlock composition admits empty or non-finite input | A12, A23 |
| F17 | P2 | Acquisition history and CSV finalization have unbounded growth | A26; static lifecycle review |
| F18 | P3 | IPv6 loopback is advertised but the listener remains IPv4 | A14 |

## Detailed findings

### F01 — P1 — Evidence errors can disable the stop fallback

**Locations:** `src/nhr9300/workflow_runs.py:882` (`stop`), `:998` (`_enforce_stop_timeout`). Related ordering deserves review in arm-lease event callbacks.

`stop` sets the cooperative event and `stop_requested`, then persists before creating the timeout monitor. A disk error exits before the monitor exists. Retrying is not corrective: `first_request` is now false, so no monitor is created. Separately, the monitor persists `emergency_fallback_requested` before invoking `emergency_stop`; a second disk error aborts the monitor itself.

**Observed:** A02 leaves the cooperative event set but no fallback monitor, including after retry. A03 simulates a missed deadline and records **zero emergency calls** when persistence fails. A03 uses a fake still-alive execution thread to isolate ordering; it does not demonstrate a physical delayed stop.

**Impact:** the independent software fallback is contingent on successful evidence I/O at precisely the moment it is needed. Cooperative cancellation may still work; the hardware watchdog is a separate protection. Neither repairs the missing fallback guarantee.

**Correction contract:** schedule safety actions independently of persistence and preserve/report the evidence error afterwards. Make stop idempotence track monitor admission rather than only `stop_requested`; ensure at most one monitor and no retry-induced loss. Add regressions for failing initial stop persistence, failing deadline persistence and successful retry after each.

### F02 — P1 — Uncertain backend state is recorded as non-energized

**Locations:** `src/nhr9300/instrument.py:354` (`configure_setpoints`), `:464` (`emergency_stop`), and runtime safety checks using `_may_be_energized`.

An active backend write precedes `read_status` and updating `_may_be_energized`. If the write succeeds but readback raises, the old false flag remains. Conversely, `emergency_stop` sets the flag false before attempting either backend stop write; both may then fail while the backend stays enabled.

**Observed:** A09 injects a readback failure after successful activation; A10 injects failure of both stop writes. In both cases, simulator `enabled=True` coexists with facade `may_be_energized=False`. A10 raises an error correctly, but its safety bookkeeping remains misleading.

**Impact:** runtime checks can skip energized-state supervision and observers can receive false-safe software state. Workflow exception cleanup often attempts another stop; this mitigates some paths but does not repair the facade's public contract.

**Correction contract:** mark potentially energized before a write that can energize, and retain an uncertain/potentially active state until disabling has been verified. Keep requested state, confirmed state and stop failure distinct. Test failures before/after each activation and stop write, including subsequent safety checks.

### F03 — P1 — The SoP transition to terminal rest lacks a timeout supervisor

**Locations:** `src/nhr9300/dynamic_control.py:92` (`_terminal`), terminal-rest handling in `sequences.py`, and the stop monitor in `workflow_runs.py:882`.

A falling/unusable SoP synchronously calls `instrument.disable()` before raising `SoPTerminalRest`. This route does not register the controlled-stop monitor. If disable stalls, terminal-rest bookkeeping and its final cleanup cannot be reached.

**Observed:** A20 runs a registered simulated SoP workflow, supplies zero SoP, and blocks only `disable` using an event. With a configured stop timeout of **0.05 s**, after **0.2 s** the backend is still enabled, no fallback monitor exists and no emergency call was made. The stall is released for cleanup. The short timeout isolates mechanism; it is not proposed as a bench setting.

**Impact:** the roadmap's bounded failed/delayed transition is not implemented for this successful-termination route. This is separate from F06: even when an alternate backend action could run, no supervisor schedules it.

**Correction contract:** make terminal-rest requests enter a supervised de-energization transition while preserving their successful terminal cause and required rest semantics. Exercise zero/low/stale SoP with fast disable, failed disable and delayed disable; verify eventual evidence is truthful even when fallback is required.

### F04 — P1 — An accepted unsafe external snapshot can disappear without a latch

**Locations:** `src/nhr9300/external_interlocks.py:145` (`submit`, commit section), runtime rule evaluation in the same manager, `src/nhr9300/service.py:660` (`submit_external_snapshot`).

Submission stores a snapshot under the manager lock and resets stability counters for unsafe data, but runtime latching is deferred to a later `status`/signal evaluation. The service performs that evaluation after `submit` returns. Another request can replace the snapshot first.

**Observed:** A21 enables a latched voltage rule with maximum 100, accepts voltage **110**, pauses that request before service evaluation, accepts the next snapshot at **90**, then resumes. Both submissions succeed; `runtime_latched=False` and only 90 remains visible. Events make the interleaving deterministic rather than relying on probabilistic thread stress.

**Impact:** a short unsafe observation can evade the promised runtime latch and controlled-stop trigger on the threaded HTTP server. No physical transient was generated; the race is demonstrated in the actual manager/service path.

**Correction contract:** atomically evaluate/record unsafe runtime observations with snapshot acceptance and keep monotonic fault history independent of the newest value. Apply the same reasoning to source rejections and health faults. Add concurrent unsafe→safe, rejection→safe and health-error→healthy regressions, ensuring one controlled stop and an immutable cause.

### F05 — P1 — Numeric validation is inconsistent at safety boundaries

**Locations:** `profiles.py:219` (`_positive`), `sequences.py:60` (`validate_profile_points`), `instrument.py:289–367` (limit/setpoint validation), `service.py:352` (stop timeout), `dynamic_control.py:176` (SoP readback comparison).

Several gates rely on positive/range comparisons without checking finiteness. Comparisons with `NaN` return false. The dynamic CSV validator checks `current` in adjacent pairs, skipping the first value. The SoP power readback comparison also admits `NaN` as not exceeding the requested ceiling. Stop timeout conversion admits `NaN`, infinity and Boolean `True`.

**Observed:** A04 validates a hardware-designated profile with `NaN` active current and permits a 9 A request under a `NaN` workflow current maximum; A07 accepts a non-finite first CSV value; A13 writes a non-finite current to the simulator; A11 accepts invalid stop timeout inputs; A19 accepts non-finite power readback as confirmation of a 200 W SoP application.

**Limits:** these are malformed-input/readback reproductions, not evidence that the IVI driver or hardware accepts a non-finite write. Ordinary JSON serialization may emit non-standard `NaN` tokens, and Python's current loader accepts them. Some newer validators already use `math.isfinite`; **static safety-limit readback verification uses `math.isclose` and rejects non-finite mismatches**. That suspected readback bypass was not confirmed.

**Correction contract:** use explicit type, finite-value and domain validation for every physical quantity, delay, duration, timeout, profile point and required readback. Reject Boolean-as-number and conversion overflow; reject non-finite JSON constants. Do not ban intentional infinity in capability defaults without checking that separate contract. Test all channels, the first/last CSV point, limits, deadlines and readbacks, across public facade and profile routes.

### F06 — P1 — A blocked backend call also blocks emergency commands

**Locations:** `src/nhr9300/instrument.py:91–105` (`_call`), `:464` (`emergency_stop`); backend IVI calls.

Backend work is serialized on one worker, and `future.result()` waits without a timeout. Emergency writes join that same queue. This preserves COM ownership but cannot provide an independent stop path if an earlier driver call never returns.

**Observed:** A08 blocks an ordinary queued simulator operation and requests emergency stop on another thread. After 250 ms the emergency request is still waiting; it proceeds only after releasing the blocked operation. This establishes serialization/deadlock exposure, not an observed production COM hang or a physical response time.

**Impact:** a controlled-stop deadline bounds monitor scheduling, not completion of the backend stop. The independent hardware watchdog may provide the actual protection; its supported conditions and retained qualification must be explicit.

**Correction/disposition contract:** bound driver calls where supported, fence further commands after worker failure, and define recovery without stale queued writes later re-energizing. A Python future timeout alone does not cancel a hung COM call. Do not introduce cross-thread COM writes as a quick fix. If a driver-independent stop cannot be provided in this phase, document the exact watchdog/procedure dependency and retain evidence for that narrower guarantee before closing this P1.

### F07 — P1 — Shutdown admission remains open after verified close

**Locations:** `src/nhr9300/service.py:219`, `:736`, `:1069–1099`; `workflow_runs.py:328`, `:1123`.

The manager/controller lacks a terminal closing/closed admission gate. The shutdown HTTP handler closes the manager before scheduling server shutdown, while existing request threads can still submit starts. A start can reopen the disconnected instrument.

**Observed:** A18 directly starts a workflow after `manager.close()`; it passes and reconnects the simulator. A27 pauses the shutdown handler immediately after real manager close, submits a workflow through a second public HTTP request, and resumes shutdown. The new request is accepted, shutdown reports `safe_close_verified=true`, and the instrument is connected again after that response.

**Impact:** the response no longer describes a stable shutdown state; a concurrent caller can restart the runtime after its last verification. The diagnostic profile is rest-only; physical energization is a consequence to prevent, not a measured outcome of this probe.

**Correction contract:** atomically close write admission before cleanup starts, reject starts/primitive writes/other lifecycle mutations throughout shutdown, and ensure already-admitted operations are drained or cancelled before final verification. Reads needed for observing shutdown may remain available. Test concurrent admission on all write routes, partial-close retries and multi-instrument cleanup.

### F08 — P1 — External numeric overflow leaves the previous safe source valid

**Locations:** `src/nhr9300/external_interlocks.py:122–143`, `:145–242`.

`float(raw_value)` can raise `OverflowError` for a large integer. Submission records a source fault only for `NHRValidationError`. This conversion failure escapes without invalidating the previous accepted source.

**Observed:** A06 first accepts a safe value of 90, then supplies `10**400`. It raises `OverflowError`, retains sequence 1/value 90, and leaves `source_rejection=None`. The integer is well within the normal HTTP body-size budget; this is a numeric conversion issue, not a huge-body test.

**Impact:** an invalid new safety snapshot is treated differently from ordinary invalid source input. The old safe snapshot remains permissive until its normal freshness deadline, rather than immediately entering the intended rejected-source state.

**Correction contract:** normalize all expected parse/conversion failures into the fail-closed source fault path before acknowledging input. Test huge integers and malformed timestamps/conversions while a required source is already safe. Coordinate with F04 so a subsequent healthy snapshot cannot erase the recorded runtime fault.

### F09 — P2 — Boolean approval/supervision semantics are not uniformly strict

**Locations:** workflow profile loader and `profiles.py:435–438`, `service.py:365–366`; analogous qualification/profile checks require review.

Safety/workflow dataclasses retain raw `approved` input, validators use truthiness, and `watchdog_enabled`/operator supervision use Boolean coercion. The string `"false"` is true in Python.

**Observed:** A05 validates a hardware-designated profile with both approvals set to `"false"` and parses watchdog `"false"` as enabled. **Registry approval and remote-control gates already require actual Booleans**, so this finding does not alone bypass registry approval or establish remote energization.

**Correction contract:** require exact Boolean values at configuration boundaries and public typed safety entry points; preserve deliberate defaults. Reject string and numeric substitutes with useful diagnostics. Test profile, service supervision, watchdog, safety limits and qualification routes, while retaining existing strict registry behavior.

### F10 — P2 — Initial evidence failure leaves an unexecutable accepted run

**Location:** `src/nhr9300/workflow_runs.py:328` (`start`, state reservation before initial persistence/thread creation).

`start` reserves the active run and idempotency mapping before persisting. If persistence fails, no execution thread is created and no rollback releases the reservation.

**Observed:** A01 injects initial persistence failure. The controller remains active; retrying the same request returns `accepted`, `created=False`, with no execution thread. This is an availability/idempotency defect, not an energization reproduction.

**Correction contract:** make acceptance transactional: either a durable runnable reservation exists, or the request has an explicit failed state/released admission. Do not leave a stop path expecting a missing thread. Test retry using the same request ID, a different request ID and recovery after service restart.

### F11 — P2 — Bundle configuration is parsed from a second read

**Location:** `src/nhr9300/workflow_registry.py:78–104` (`WorkflowBundle.load`).

The loader captures profile/CSV bytes for the digest, then calls the profile loader on the live source files. A concurrent edit can make validated configuration differ from the hashed/frozen bytes.

**Observed:** A24 changes the workflow power maximum from 500 to 499 between capture and parsing, then restores the original file. The bundle's frozen bytes contain 500, its configuration contains 499, and `verify_unchanged()` passes. This requires an edit-and-restore interleaving; a normal edit left on disk is correctly rejected by drift checks.

**Impact:** immutable-bundle identity no longer guarantees identity of parsed admission/control metadata. The probe demonstrates inconsistency, not an arbitrary-file-write vulnerability or a complete unsafe execution chain.

**Correction contract:** validate and construct runtime metadata exclusively from the captured bytes, including referenced CSVs. Use the same representation for digest, admission, materialization and execution. Test edits during profile and CSV loading, including restoration after capture.

### F12 — P2 — Local HTTP controls lack browser-origin/host admission checks

**Locations:** `src/nhr9300/service.py:760` (`_json_body`), `:1066` (`do_POST`), listener construction.

Loopback binding limits network reach, but the service does not verify request Host, Origin or JSON media type. Knowing approved workflow metadata is sufficient to submit a write request using a simple content type.

**Observed:** A15 sends an actual localhost workflow POST with `Origin: https://audit.invalid`, `Host: audit.invalid` and `Content-Type: text/plain`, containing otherwise valid registered simulator request data. It receives **202 accepted**. No browser was used and no hardware acknowledgement was bypassed.

**Security inference:** these missing checks expose a browser-facing local-control boundary relevant to CSRF/DNS-rebinding scenarios. Modern browser local-network protections and workflow gates affect exploitability; a complete exploit was not established. The read-only monitor's CSP does not protect the separate control listener.

**Correction contract:** specify trusted loopback authorities, reject foreign browser origins, and require the documented JSON content type for controls; keep non-browser clients without Origin working under a defined contract. Consider an unguessable control token if origin checks cannot meet the trust model. Cover legacy and versioned routes, shutdown, IPv4/IPv6 Host syntax and the 32-/64-bit client integration. Do not introduce an incompatible authentication redesign without a defined need.

### F13 — P2 — Acquisition-thread liveness is mistaken for acquisition health

**Location:** `src/nhr9300/arm_lease.py:472–500` (`_require_safe_renewal`).

Renewal checks collector `running`/`error`, but freshness is checked against a measurement supplied by the control loop. A collector blocked in a sink/callback can still report running without a new acquisition sample.

**Observed:** A22 supplies a collector whose latest sample is 100 s old but whose thread is running and error is absent. A fresh control measurement, matching setpoints, watchdog and safety readback allow renewal. This is a focused gate injection, not a measured long-running blocked collector.

**Impact:** control measurement freshness still protects that check, but the stronger promise that service-owned acquisition remains healthy/recording is unverified. Evidence can silently stop advancing while the arm lease is extended.

**Correction contract:** define and supervise acquisition progress separately from control freshness, using sample age/progress and explicit recording health. Decide whether slow optional sinks can stop acquisition or must be isolated. Test stalled disk/sink/callback with a still-responsive control loop and verify the chosen stop/evidence behavior.

### F14 — P2 — Cached CSV metadata can describe the previous operating mode

**Locations:** `src/nhr9300/acquisition.py:333` (`_row`), `src/nhr9300/sequences.py:353` (`_csv_directional_totals`).

The CSV uses current measurements/context but caches status/setpoints for the default one-second refresh interval. No transition invalidation associates that cache with the current command generation. Directional total reconstruction relies on the CSV state field.

**Observed:** A25 creates a charge row at 2 A, transitions to discharge at 3 A, and immediately creates another row. Actual status is discharge/3 A; the new CSV row still reports charge/2 A. The metadata mismatch is directly reproduced. Its exact downstream energy-total error was not separately quantified.

**Impact:** rapid transitions produce internally inconsistent evidence and can misclassify directional totals. Reading status more often everywhere would increase driver load and is not the only solution.

**Correction contract:** invalidate/synchronize status metadata on commanded transitions or record command generation and observation timestamp explicitly. Define how directional totals handle boundary samples and counter resets. Test charge→discharge, active→rest and SoP updates below the refresh interval; compare live totals, report totals and reconstructed CSV totals.

### F15 — P2 — A silent SSE read survives observer close

**Locations:** `src/nhr9300/client.py:472–476` (`events`, `timeout=None`), `:763` (`ManagedEventObserver.close`).

The stop flag is checked while consuming lines, but close only joins the thread. It neither interrupts the live HTTP response nor bounds its silent read.

**Observed:** A17 uses a localhost peer that sends SSE headers and then stays silent. `close(timeout_s=0.05)` returns with the observer thread alive. Releasing the peer allows cleanup. The ordinary NHR service sends keepalives, so this is a degraded-peer/client-lifecycle defect rather than normal service behavior.

**Correction contract:** interrupt the owned response or use a bounded read/cancellation mechanism; prevent reconnect after close and expose failure to stop. Test silent-after-headers, partial events, reconnect and repeated close, without turning observer closure into a service stop.

### F16 — P2 — Generic interlock providers do not always fail closed

**Location:** `src/nhr9300/interlocks.py:34–84` (composition and validation).

Flattening loses per-provider completeness. An empty required callback can be masked by the static supervision provider. Separately, `NaN` timestamp comparisons pass freshness checks.

**Observed:** A23 combines a safe static provider with an empty callback and validates one signal successfully. A12 accepts a safe callback signal with non-finite monotonic timestamp.

**Limits:** current active required external rules generate missing/unsafe signals through `ExternalInterlockManager`; these probes do not show that ordinary M5 required-rule absence passes. That manager deliberately returns no signals while inactive, so rejecting every empty provider indiscriminately would break valid idle behavior.

**Correction contract:** distinguish mandatory/active providers from optional/inactive providers, preserve completeness at composition boundaries, and validate timestamp/age finiteness and future-age semantics. Test mixed providers and idle→active transitions, retaining the public callback contract.

### F17 — P2 — Long acquisition/evidence finalization has no resource bound

**Locations:** `acquisition.py:113`, `:240–261`, `:304–314`, `:387`; `sequences.py:402–449`; `execution.py:74–84`.

The acquisition retains every sample time and copies/scans that history for statistics. CSV snapshot loads the entire service CSV as dictionaries while holding the sink lock; sequence extraction builds additional filtered lists. Artifact description reads whole files into memory even though streamed hashing exists elsewhere. Service acquisition can include time before the workflow, so growth is not limited solely by stage duration.

**Measured:** A26 loads 10,000 representative 19-column CSV rows. A 2,408,367-byte file retains **8,841,481 traced bytes** after snapshot, peaking at approximately 8.88 MB before additional sequence lists. Actual field lengths vary; do not extrapolate this fixture as an exact production memory forecast.

**Risk, not induced failure:** memory and finalization/lock time grow with accumulated history on the 32-bit service. No out-of-memory, lost sample or physical stop was generated by this fixture. The supported maximum session duration remains a capacity question.

**Correction/disposition contract:** stream sequence extraction and hashing, maintain bounded/online statistics, and isolate per-run evidence from unrelated service history. Benchmark the largest supported acquisition, multiple stages and repeated runs in the 32-bit process; retain peak memory and maximum sample-gap measurements before claiming long-session capacity.

### F18 — P3 — IPv6 loopback configuration is accepted but cannot bind

**Locations:** `service.py:1257` (`build_server`), analogous monitor host validation/server construction.

`::1` passes the local-host whitelist, but the HTTP server uses the IPv4 address family.

**Observed:** A14 receives `gaierror` when constructing the service with the advertised IPv6 loopback host. No external listener is created.

**Correction contract:** implement an IPv6 loopback listener consistently or reject it with an explicit supported-host message. Cover service, monitor and client URL/Host formatting.

## Architecture, duplication and unused-code review

The main responsibilities are appropriately separated: the facade owns serialized backend access, the service owns instruments/acquisition/admission, workflow execution owns the run lifecycle, SoP owns operating-power reduction, the external source manager owns decoded-data freshness/rules, and the monitor remains read-only. A production search found `_backend` access confined to the facade; backend construction and qualification code are explicit paths. No need for a wholesale architectural rewrite was identified.

The following cleanup opportunities are supported by concrete overlap. They are distinct from the reproduced safety findings and should not be counted as additional bugs:

| Area | Observation | Recommended boundary |
|---|---|---|
| Workflow lifecycle | `execution.py:136` and `:450` independently implement validation, preflight, safety writes, execution, report assembly and cleanup. Their supported features/report fields differ. | Share common lifecycle primitives while preserving explicit standalone feature limitations; do not silently enable service-only sources/renewal in the CLI. |
| Terminal safety state | Workflow final verification requires disabled inactive output, zero setpoints/channels and watchdog off; managed service close checks disabled inactive output/watchdog but has a narrower zeroing contract. | Name/document the distinct guarantees or share the required final-state predicate; avoid reporting them interchangeably. This audit did not classify retained disabled setpoints alone as an energized-state bug. |
| Conditions | Wait and dynamic-profile loops contain parallel termination/duration/measurement logic. | Extract a tested condition-evaluation/termination-detail contract after preserving sampling and CSV timing. |
| Counter aggregation | Live run accumulation, CSV directional totals and qualification calculations have related but distinct reset/direction rules. | Establish one documented counter-reset/sign contract; share only truly identical parts. Resolve F14 before deduplicating. |
| Validation | Newer finite/Boolean helpers coexist with truthiness/range-only legacy gates. | Reuse small domain-specific validators, with contextual error messages and explicit capability-default exceptions. |
| Evidence | Streaming `describe_file` and whole-file reads coexist; global CSV history is reconstructed repeatedly. | One streamed descriptor/hash path and one per-run evidence owner. |

A static AST/reference inventory of all production modules found no obvious completely unreferenced private definition by name/attribute search. This is a screening result, **not proof that every function is useful**: public exports, entry points, protocols, callbacks and hardware-only paths make reference counting incomplete. No function is recommended for deletion solely on this audit's counts. Broad cleanup should require a demonstrated replacement/obsolete contract plus applicable tests, not speculative dead-code removal.

## Security and hypotheses checked without a confirmed finding

- Registry approval, digest comparison, changed-source rejection and physical remote-control acknowledgement are real separate gates; F09/F11/F12 do not establish that all are bypassed together.
- Local monitor assets render dynamic text with `textContent`; the monitor provides CSP/security headers and restricts writes. No DOM HTML injection sink was identified in the inspected assets.
- YAML loading uses `safe_load`. The inspected production source contains no `eval`, pickle deserialization or `shell=True` execution path. This is bounded code inspection, not a dependency/supply-chain audit.
- A16 sent a deliberately incomplete HTTP body and checked server closure. Request threads are daemon threads; `server_close()` **did not block** waiting for them. The suspected shutdown join defect is rejected. Client-abort transport traceback during this probe is diagnostic cleanup noise, not a failing baseline test.
- Safety-limit readback uses `math.isclose` and rejects `NaN` mismatch. F05's SoP readback defect must not be generalized to that verifier.
- Existing tests cover nominal stop, source freshness, idempotence, exclusivity, recovery and bounded observer queues. New failure-path probes complement rather than replace these scenarios.

## Correction and release worklist

1. **Safety/lifecycle first:** F01, F02, F03, F04 and F07. Implement truthful state plus admission/stop ordering, with deterministic failing regressions before correction. Ensure final rest remains correct and successful SoP termination is not turned into an ordinary failed run.
2. **Boundary validation:** F05, F08 and F09; repair F10's transactional acceptance and F11's byte/configuration identity. Exercise both approved-workflow and public primitive paths.
3. **Driver-failure contract:** resolve F06 through supported driver bounds/fencing or an explicitly accepted narrower guarantee with existing/new watchdog evidence. A software patch alone cannot establish physical protection against a hung driver.
4. **Evidence/client/security consistency:** F12–F16; align metadata, acquisition health, observer close and local HTTP trust assumptions. Preserve the read-only monitor and 64-bit client/32-bit service contract.
5. **Capacity/interface:** qualify/dispose F17 and correct F18; then consolidate proven duplication where it reduces future drift. Avoid adding M6.5 or unrelated expansion features.
6. **Closeout:** rerun the complete suite plus the new regressions, inspect the built wheel/entry points/assets, update operator/validation documentation and changelog against the final baseline, and select retained physical evidence for affected scenarios. Publish v0.3.0 only after findings have a recorded resolution/disposition and the separately staged release review is complete.

For each correction, record the finding ID, regression demonstrating the previous behavior, corrected observable result, relevant remaining physical qualification and final commit. The audit does not authorize an unsupervised physical campaign. It intentionally stops before source correction so this baseline and its findings remain reviewable.
