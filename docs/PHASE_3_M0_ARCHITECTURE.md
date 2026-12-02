# Phase 3 M0 — Integration architecture and acceptance scenarios

Decision record for v0.4.0, 2026-12-02. The [Phase 3 contract](PHASE_3_CONTRACT.md)
defines the release outcome. Implementation and evidence are tracked in the
[roadmap](../ROADMAP.md).

## Baseline and interface inventory

| Engine | Starting revision | Baseline |
| --- | --- | --- |
| NHR-RT | `97a8ba2d7d5be7febfa24462830a91d08ceaf386` | `dev` after merging the SoP scaling and recording changes |
| CAN-PY | `e49c6e19679547815d27296975fca104dabbd3c0` | Checked-in capture, forwarding and merge code in both local checkouts |

Use this revision pair for the first simulator fixtures. Record the exact pair
and configuration again when each integration test is run. CAN-PY's local
`dev` session work under `src/canpy/session/` is outside the pinned baseline.
Its draft reserves `inputs/dbc`, `sources/can`, `sources/nhr` and `derived`,
with a CAN-PY-owned manifest and a canonical Parquet recording. Finalization
and persistence are unfinished in that draft. Borrow its directory convention
for portable evidence and keep the two manifest contracts independently
versioned. M5 starts with the finalized CAN capture manifest and its CSV role
that the checked-in merge reader supports.

| Surface | Available at the baseline | Work scheduled |
| --- | --- | --- |
| Discovery | NHR `GET /api/v1/configuration` provides API versions, contract versions and capabilities. `GET /api/v1/instruments` returns the inventory. CAN-PY has a configured capture CLI and Python library. | M1 adds a CAN-PY worker handshake and discovery of available CAN capabilities. Use the service inventory and configuration for NHR. Verify which selected-cycler capability fields are exposed and extend the service's read contract as needed. |
| Live data | NHR provides versioned `runtime` and `events` per instrument. CAN-PY decodes frames with a reception UTC timestamp and forwards configured BMS signals directly to NHR. | M1 exposes basic CAN data independently of file writing. M2 adds latest-value metadata, bounded CAN updates and plots, and completes SoP presentation through the NHR runtime contract. |
| Capture | CAN-PY closes files and writes a capture manifest with source roles and a capture ID. The capture loop starts and stops the BMS forwarder. NHR has a rotating acquisition log and a single dedicated recording slot used for preflight and workflows. | M3 separates CAN worker and capture lifetimes. Both engines expose capture start, state, lookup and stop by ID. Add a dedicated manual NHR recording sink to the existing acquisition stream. |
| Workflow | NHR lists workflows and offers preflight, start with `request_id`, exact-run lookup and stop. It binds approved profiles to an instrument and bundle digest. | M4 exposes a validated profile preview and recovers ambiguous starts by read-only request lookup scoped to the selected instrument. Evaluate early step completion in M4. |
| Files and merge | CAN-PY's `canpy.tools.merge_nhr_csv` resolves a closed CAN CSV and an exact run through the NHR API, verifies the manifest and selected NHR artifact, and calls `MergedCSVWriter`. NHR provides `session`, `sequence` and `stage` artifacts when available. | M5 adds manifest-based offline resolution and manual-pair inputs to CAN-PY's post-processing interface. Reuse the writer and preserve existing CLI behavior. |

## Processes, configuration and authority

Keep the common launcher and browser server in NHR-RT, in a separate 64-bit
operator application with its own entry point. Reuse applicable local assets
from `nhr9300-monitor` and preserve the read-only monitor entry point. A bench
configuration identifies the executable and configuration for each engine,
expected local endpoints, data roots and compatible versions. The launcher
attaches to a compatible existing process or starts the configured process
when the operator enables that source. A mismatched listener is reported and
left under its existing owner. The app can continue with an available source
in the corresponding independent mode.

| Process | Owns |
| --- | --- |
| 64-bit NHR-RT operator app | Loopback browser interface, source selection, operator session and pending operation records, evidence references and post-processing requests |
| CAN-PY worker in its own 64-bit environment | CAN device, decoding, display feed, BMS forwarding directly to NHR-RT, CAN writers and finalized capture manifests |
| NHR-RT service in its 32-bit environment | IVI-COM, cycler connection, acquisition, approved registry, workflow commands, bench protections, evidence and final cycler verification |

Use versioned local process interfaces. Probe NHR service contracts and
capabilities through `configuration`. The CAN handshake identifies the engine,
build, contract versions and supported operations. Record the build identifiers
used for validation and gate each operation on its required compatible
contracts. Distinguish an unavailable engine, an incompatible contract and a
disabled capability in the UI. Use loopback with explicit endpoint
configuration, local static assets and same-origin browser requests. Check
Host and Origin on browser mutations, validate operation payloads and keep
arbitrary engine commands and filesystem browsing outside the browser API.

The orchestrator can submit a registered workflow ID, digest, request ID and
operator acknowledgement to NHR-RT. The service evaluates admission,
protections and stop, and publishes the result. Detaching the browser leaves
both engines and their active operations in service. After an orchestrator
restart, attach and reconcile from the session record before accepting a
conflicting command. Engine shutdown is an explicit, separate action through
the engine's lifecycle interface.

## Operator flow

1. Open the local interface. Check source availability and compatibility.
   Choose CAN-only, NHR-only or combined mode. In NHR modes select one cycler
   and inspect its configuration. Start an operator session with the DUT and
   test context. Keep that cycler binding for the lifetime of the session.
2. View live data and, as needed, start an independent manual capture or a
   coordinated capture. Show the capture IDs and the observed source states.
3. For a workflow, select and preview an approved profile. In combined mode
   verify that the linked CAN capture is active and BMS publication is healthy
   before combined preflight. Review blockers, choose the automatic merge
   option, then explicitly confirm the start. Keep the operator-visible
   request tied to that cycler, profile digest and CAN capture.
4. Follow the same run after reopening the interface. Request an exact-run
   stop when needed. Show stop acceptance, terminal outcome, final cycler
   verification and evidence finalization as distinct facts.
5. Close the remaining manual captures. Open the originals and manifests.
   Run or retrieve the merge once the selected sources are finalized. Show
   waiting, running, success or the reason no CSV could be produced.

## Durable record and transitions

Store a schema-versioned `operator-session.json` under the configured sessions
root, in one UUID-named directory per operator session. The orchestrator is its
single writer and atomically replaces the complete record. Write an intent
before sending an engine mutation. Keep the record on a local writable volume
and serialize concurrent commands for that session. Persist the DUT and test
context, mode, selected cycler, engine configuration identity and versions,
profile ID and bundle digest, UTC timestamps, requested merge policy,
operation IDs, confirmed engine IDs and evidence references.

The session holds each engine's manifest identity and location. Link exact
source roles and hashes from the producer manifests and keep engine evidence
immutable. Within a portable bundle, use validated relative paths under
`sources/` and `derived/`. Until files are exported, resolve producer references
under the configured evidence roots. Expose files by known role and ID. A
failed export or missing file leaves the original link and its status visible.

| Entity and owner | Identity | State and reconciliation |
| --- | --- | --- |
| Operator session · orchestrator | Session UUID | Open to closing to closed. Pending operations or unknown engine states remain visible after reopening and prevent conflicting operations. A session can close with a recorded evidence failure once its operations are reconciled. |
| Manual capture · source engine | Engine capture ID and persisted start-request UUID | Starting to active to stopping to finalized or failed. An interrupted or unreachable engine yields an explicit unconfirmed state until it can answer or the capture evidence is reconciled. Repeating stop targets the same capture. |
| Preflight · NHR-RT | Selected cycler and exact workflow ID/digest, with an orchestrator attempt UUID | Pending, passed, blocked or unconfirmed. A timeout requires reconciliation before another preflight or start. M4 verifies what the service can expose for recovery of in-flight preflight. |
| Workflow · NHR-RT | Persisted start-request UUID and service run ID scoped to the cycler | Follow the service's accepted, active and terminal states. Recover by exact run ID or request UUID. Track final cycler verification and recording finalization independently of workflow outcome. An interrupted service run keeps the service's recovery rules. |
| Merge · orchestrator, writer in CAN-PY | Job ID tied to exact source identities, hashes, scope and options | Waiting for evidence to running to succeeded or failed. Recover a complete published CSV and report by job ID. Retry a failed or interrupted merge against the same immutable inputs with a new attempt for that job. |

**Ambiguous response.** Treat a transport timeout as an unknown outcome.
Reconcile by the persisted identity with read-only queries. Repeating the same
idempotent request may recover a known operation. For workflow start, a
same-ID POST can also create a run if the original request never arrived.
Following the confirmation window, resolve by read-only lookup and require a
fresh confirmation before any request that can create a run. The service
continues to enforce its own admission and stop policies. For M1-M4 simulator
scenarios, use provisional UI budgets of 5 s per status/admission request,
30 s for the operator's start confirmation, and 15 s before reporting a
capture transition as unconfirmed. Preflight has its own operation duration.
These budgets govern what the UI displays. Engine operations continue according
to their respective contracts. Reconcile late responses by the original ID.

**Coordinated capture.** Journal one parent request and a child UUID per
source. Reconcile both child results. If either fails, stop only a capture
confirmed to have been created by that parent. Reapply this rule if a delayed
response identifies a late start. A pre-existing capture remains independently
controlled. Show an unconfirmed stop until the engine verifies it. Revisit
status and idempotence after worker restart using the same persisted intent.

**Independent recording lifecycles.** CAN health publication belongs to the
CAN worker and stays active independently of capture writers. The NHR
manual-capture sink uses the collector's existing samples, its own bounded
writer and its own manifest. Keep preflight and workflow sinks and their
artifact identities service-owned. A manual disk or writer failure is visible
as a manual capture failure. Preserve the service's existing safety response
to acquisition or workflow evidence faults.

## UTC timeline and SoP

Use the producer's timestamp for every point. For CAN-PY at this baseline
that is acquisition-process reception UTC, and for NHR it is the measurement
UTC. Keep source identity, sequence where available, unit and health with
each series. Keep freshness and expiry checks monotonic within the producer.
Show never received, stale and disconnected separately. Break traces across
gaps. At the cursor use a source sample at or before the cursor within its
freshness window and show its timestamp or age. On reconnect, fetch a fresh
snapshot, resume live updates and show any unobserved interval as a gap.
Flag invalid or regressing timestamps and keep historical points out of the
latest-value state. Display unknown units explicitly.

Use a 10-minute live retention window and a 6,000-sample ceiling per plotted
series as the initial M2 test target. Test with 100 CAN signals, 1,000 decoded
signal updates/s aggregate, 10 CAN traces selected at 10 Hz, and NHR voltage,
current and power at 10 Hz for 30 minutes. Bound the update queue, batch
rendering and cap points drawn by the viewport. Verify that buffering plateaus,
freshness is visible after disconnect, the cursor remains responsive and a
slow viewer leaves acquisition and BMS publication running. This is a
simulation load target. Tune it after measuring the intended bench PC.

Show the service's `effective_power_limits.active_sop` decision. In an
active direction, display the scaled DUT limit, requested workflow power,
applied power and contemporaneous measured power in W. The service currently
publishes these magnitudes as `sop_w`, `requested_w` and `applied_w`; label
the scaled basis explicitly and expose the factor or provenance in M2. NHR
signed power is positive in charge and negative in discharge. Keep direction
explicit when presenting positive command and limit magnitudes. A strictly
lower SoP than `approved_w` is binding. Equality is a tie with the approved
ceiling. M2 should expose that decision from the service and test all three
cases, including a tighter non-SoP ceiling. If a required SoP signal is lost,
show its freshness and the service's resulting run state.

## Merge sources and policy

- **Workflow** uses the linked finalized CAN capture's CAN CSV and the exact
  NHR run's finalized `session_measurements` artifact. Phase 3 passes
  `session` explicitly, overriding the current CAN-PY profile default of
  `sequence`. The window includes pre/post rests recorded inside that run
  when the CAN capture overlaps them. Preserve the existing explicit
  `sequence` and `stage` choices in the CAN-PY interface. A stopped run can
  merge when its evidence is finalized and the required artifacts verify.
- **Combined manual captures** expose the originals and an on-demand merge.
  The operator selects the exact finalized CAN and NHR manual capture IDs
  linked to the session. The NHR input is the manual capture's measurement
  CSV in the schema consumed by the current writer. Its manifest must
  provide the instrument, capture ID, bounds, role and file integrity
  metadata. Workflow evidence has its own merge selection.
- **Resolution** uses producer manifests and verifies schema, identity,
  finalization, role, size and SHA-256. For workflow evidence, the online
  adapter resolves the manifest through the exact terminal run. For offline
  use, preserve the exact terminal run record plus its matching
  `session-evidence.json` and source files, with an archive mapping for any
  absolute paths in the original manifest. The offline reader applies the same
  terminal and integrity checks. An interrupted, unfinalized or inconsistent
  input yields a visible error with the original sources still accessible.
- **Output** uses CAN-PY's overlap rules, NHR timestamp grid, stale threshold,
  selected signals and existing sign and unit conventions. Record the applied
  parameters, hashes, UTC overlap and exact input IDs in the report. Write the
  CSV and report to job staging paths and publish the completed pair together.
  Automatic workflow merge waits for both exact inputs to finalize, in either
  order, and reconciles after reopening. An on-demand retry reuses the selected
  inputs and exposes any new error. Empty overlap is an error.

## Acceptance scenarios

| Contract scenario | Simulation and evidence | Supervised bench |
| --- | --- | --- |
| Independent access and capture · M1-M3 | Use the same launcher with each other engine down, then both present. Use two simulated cyclers, version mismatch and source disconnect. Change selection before a session, verify fixed identity during it, and retrieve each capture's original files and manifest. | M7 confirms the intended adapters, cycler identity, live data and files in both independent modes. |
| Combined workflow and SoP · M2-M4 | Start CAN capture before preflight. Check approved-bundle preview, blocker and digest mismatch. Replay mixed rates, gaps and reconnect at the target load. Exercise charge/discharge, scaling, binding/tie/static ceiling and signal loss. Record the request/run IDs, source ages and requested/applied/measured values. | M7 uses an approved DUT, workflow and configuration to confirm real measurements, SoP and the operator sequence. |
| Partial coordinated start · M3 | Fail each side in turn, delay a successful start past the timeout, repeat a request, keep a pre-existing capture and fail to confirm a compensating stop. Verify IDs and engine states. Stop manual NHR and workflow recording in both orders and independently inspect the outputs. Confirm BMS forwarding survives CAN writer stop. | Demonstrate normal capture and evidence closure during the M7 trial. Fault scenarios use simulation unless separately approved for the bench. |
| Recovery and stop · M4 | Lose start response before and after engine admission, reopen the browser during a run, restart the orchestrator, repeat the same stop and simulate missing final verification. Check whether the exact run exists, that expired confirmation cannot launch a new run, and that stop, outcome, verification and evidence states remain distinct. | M7 observes the same run ID after reopening, records the controlled stop and checks final cycler verification. |
| Files and post-processing · M5 | Finalize CAN and NHR in both orders. Reopen while waiting. Compare session-scope output with the existing CLI on matching inputs and settings. Verify on-demand workflow and manual-pair merges, service-offline archive use, stopped and interrupted runs, tampered files, no overlap and retries. Record the manifests, CSV, report and failure states. | Retrieve both originals, manifests and merged output from the M7 combined run. |

Run all five scenarios on the revised UI in M6 and on the identified
installation candidate in M7. The M0 review covers interface ownership, normal
and partial transitions, lost responses, reopening and failed finalization.
Behavioral results belong to the corresponding implementation milestones.
