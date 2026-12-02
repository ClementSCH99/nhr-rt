# How to operate NHR Remote Testing

## Purpose and safety boundary

This guide explains how to use `nhr9300-run`, `nhr9300-service`,
`NHRServiceClient`, the workflow registry, runtime/SSE observability and the
generated evidence. It includes simulation, diagnosis and supervised hardware
preparation examples.

Simulation and software tests are not physical validation. No example profile,
timeout, limit or acknowledgement in this repository is automatically approved
for hardware. Physical execution requires all of the following:

- an engineering-reviewed exact workflow bundle;
- the correct resource and serial number;
- approved safety limits and controlled-stop policy;
- a successful current-session preflight;
- an operator present at the bench;
- an accessible independent emergency stop;
- explicit authorization for that physical run.

Never interpret a client exception, closed console, HTTP timeout or SSE EOF as
proof that physical output is off. Confirm terminal run evidence and the final
safe-state readback.

Use the guide by task:

- first simulation: sections 3-6;
- service configuration and Python client: sections 6-17;
- monitor and physical preparation: sections 18-24;
- guided operator console: section 25;
- Phase 3 bench launcher and CAN/NHR observation: [bench simulator guide](../examples/bench-simulation/README.md);
- CAN/BMS external snapshots: section 26;
- finalized evidence and downstream merge: section 27;
- troubleshooting: section 21.

## 1. Mental model

```text
64-bit client / monitor
        |
        | HTTP requests + SSE observations
        v
127.0.0.1:9300
32-bit nhr9300-service
        |
        | sole ownership of connection, acquisition and control
        v
Simulator or IVI-COM NHR9300
```

The persistent service owns instrument resources. Clients are replaceable
observers/requesters. Several consequences follow:

- closing a client does not stop a workflow;
- `connect()` asks the service to initialize its instrument runtime;
- compatibility `disconnect()` detaches the caller but does not close the
  service-owned connection or stop acquisition;
- an SSE subscriber owns only its event queue;
- service shutdown, not client shutdown, releases the service-owned resources.

## 2. Choose the operating mode

| Need | Use | Why |
|---|---|---|
| Validate one profile locally | `nhr9300-run --simulate` | Shortest autonomous path; process ends with the workflow |
| Run one supervised physical profile locally | `nhr9300-run --hardware` | Direct single-run lifecycle, still subject to all hardware gates |
| Serve several 64-bit clients | `nhr9300-service` | Persistent 32-bit owner with HTTP API |
| Remotely start only reviewed workflows | Service workflow registry | Client selects an immutable local workflow by ID and digest |
| Observe consolidated live state | `NHRServiceClient.runtime()` or monitor | Read-only status, measurements, limits, alerts and workflow state |
| Observe CAN, NHR or both in one browser | `nhr9300-bench` | Source discovery, selected cycler, live observations and operator session record |
| Consume live updates | `client.events()` | SSE stream; suitable for UI, not durable evidence |
| Prove what happened | Terminal `report.json` and referenced CSVs | Durable run evidence |

Use the standalone runner while developing profile logic. Use the service when
the persistent ownership model, remote clients, live monitoring or registered
workflow authority is part of the scenario.

## 3. Requirements and environments

### Common requirements

- Windows for the physical IVI-COM driver;
- Python 3.12 or newer;
- this package installed in each environment that runs a CLI or imports the
  client;
- localhost access to the configured service port;
- a writable evidence directory.

### Recommended split

| Environment | Bitness | Typical contents | Purpose |
|---|---:|---|---|
| `.venv32` | 32-bit | base package, `ivi` extra, COM driver | service, physical backend, standalone runner |
| `.venv64` | 64-bit | base package and client application | client scripts and monitor |

The public client has no IVI dependency. It can run in 64-bit Python while the
32-bit service owns the physical driver.

Install the development/simulation environment:

```powershell
python -m pip install -e ".[test]"
```

Install the physical service dependencies in 32-bit Python:

```powershell
.\.venv32\Scripts\python.exe -m pip install -e ".[ivi]" --no-build-isolation
```

Confirm bitness and interpreter paths:

```powershell
.\.venv32\Scripts\python.exe -c "import struct,sys; print(struct.calcsize('P')*8, sys.executable)"
.\.venv64\Scripts\python.exe -c "import struct,sys; print(struct.calcsize('P')*8, sys.executable)"
```

Expected result: 32 bits for the service environment and 64 bits for the client
environment.

### Evidence directory recommendation

For repeatable qualification runs, prefer a local, non-synchronized path with
simple characters. OneDrive can temporarily lock files during atomic state
replacement. For example:

```json
{
  "output_dir": "C:/nhr-runs/session-2026-09-08"
}
```

Verify that the operator account can create, replace and remove files there
before the session. Do not silently redirect evidence after a run starts.

## 4. Discover the command line

Every CLI exposes its current options through `-h`:

```powershell
.\.venv32\Scripts\nhr9300-run.exe -h
.\.venv32\Scripts\nhr9300-service.exe -h
.\.venv64\Scripts\nhr9300-monitor.exe -h
.\.venv64\Scripts\nhr9300-operator.exe -h
nhr9300-doctor -h
nhr9300-bundle -h
```

Two commands inspect without connecting an instrument:

```powershell
nhr9300-doctor --config .\examples\service.simulator.json
nhr9300-bundle inspect .\path\workflow.json
nhr9300-bundle digest .\path\workflow.json
```

`nhr9300-doctor` does write/replace/delete a small diagnostic file below the
configured `output_dir`; it performs no backend connection or control action.

### Capture physical capabilities once

For a stable physical setup, capture the NHR capabilities once while the output
is disabled. The command only connects, reads status/identity/capabilities, and
closes; it never arms or enables the output. It refuses an offline instrument,
an identity mismatch, an energized state, an envelope above the observed
hardware values, or an existing destination file.

```powershell
.\.venv32\Scripts\nhr9300-capabilities.exe `
  --instrument-id nhr-79503 `
  --resource "DC PM 1" `
  --expected-serial-number 79503 `
  --max-current-a 333 `
  --max-voltage-v 330 `
  --max-power-w 100000 `
  --output .\approved\capabilities\nhr-79503.json
```

Reference that identity-bound manifest from the IVI instrument entry:

```json
{
  "id": "nhr-79503",
  "backend": "ivi",
  "logical_name": "DC PM 1",
  "capability_manifest": "capabilities/nhr-79503.json"
}
```

The service then uses the reviewed envelope from the manifest instead of
querying capabilities again. It still verifies the connected logical name,
serial number, and part number on every new service connection. Hardware
capability does not replace DUT safety limits: every workflow profile must
remain independently approved and may be more restrictive.

Use the installed executable from the intended virtual environment. This avoids
accidentally running a global or wrong-bitness installation.

## 5. First autonomous simulation

Start with a reviewed copy of an example, not a physical profile. The following
shape describes a 5-second rest:

```json
{
  "test_description": "Learning rest simulation",
  "bench_description": "Simulator only",
  "stop_procedure": "Simulator cleanup only",
  "expected_resource": "sim-learning",
  "expected_serial_number": "SIM-9300",
  "simulation_initial_voltage_v": 90.0,
  "watchdog_enabled": true,
  "safety_limits": {
    "charge_current": 5.0,
    "charge_voltage_max": 100.0,
    "charge_power": 500.0,
    "discharge_current": 5.0,
    "discharge_voltage_min": 80.0,
    "discharge_power": 500.0,
    "approved": true,
    "profile_name": "APPROVED FOR SIMULATION ONLY"
  },
  "workflow_limits": {
    "max_current_a": 3.0,
    "max_power_w": 250.0,
    "max_stage_duration_s": 10.0,
    "max_sequence_duration_s": 15.0,
    "approved": true,
    "profile_name": "APPROVED FOR SIMULATION ONLY"
  },
  "stages": [
    {"name": "rest", "type": "rest", "duration_s": 5.0}
  ]
}
```

Run it:

```powershell
.\.venv32\Scripts\nhr9300-run.exe --simulate `
  --profile .\runs\learning\rest.json
```

The command prints the report path and `PASS` or `FAIL`. Inspect the report even
after PASS: confirm the selected workflow, termination reason, elapsed time,
sample count and final safe state.

### Duration and termination are different

A static active stage without a termination condition passes when its duration
elapses. For a static active stage with a termination condition, `duration_s`
remains its maximum active duration. If the condition is still unmet, output is
disabled and the workflow skips to its final rest. The run is recorded as `stopped`, with
`duration_limit` and `condition_met: false` in the report, rather than failed.
For a `csv_profile`, reaching the last CSV timestamp is the normal
`profile_end` termination, even when external conditions remain unmet. Its
`duration_s` is a separate upper bound; it triggers the controlled final rest
only if execution has not completed the CSV by that bound.

### Several normal stage termination conditions

An active stage can use `termination_conditions` instead of the legacy single
`termination`. Conditions are checked in profile order on each cycle. The first
one met ends that stage with `passed`; the report identifies its index, signal,
value, and, for BMS data, the exact snapshot sequence and timestamps. For a
static stage, an unmet condition at `duration_s` leads directly to final rest.
For a CSV stage, its profile end remains a normal termination. An immediate valid
condition also ends the stage immediately. Conditions do not apply during a
following rest stage.

Each configured condition is evaluated every cycle using the current valid
measurement or snapshot; there is currently no debounce. If several are true in
one cycle, the first in the JSON array wins. A successful condition ends the
active stage through standby and disabled output, then advances to the next
configured stage. A rest stage continues for its reviewed duration while the
interlocks remain active. A critical interlock violation stops the whole
workflow. `termination_conditions` and legacy `termination` cannot appear
together in one stage. CCCV retains its built-in current cutoff after voltage
activation; any configured conditions are evaluated before that cutoff.

For example, a discharge may stop on either discharged capacity or the BMS
minimum cell voltage:

```json
"termination_conditions": [
  {"field": "capacity_ah", "operator": ">=", "value": 50.0, "relative": true},
  {"type": "external", "source_id": "bms-poc-v2", "signal": "MinCellVolt",
   "operator": "<=", "value": 2.75, "max_age_s": 2.5, "unit": "V"}
]
```

The external signal must also have a runtime interlock with a strictly more
extreme threshold on the same source, signal and unit, such as `minimum: 2.65`
V for this example. The service checks interlocks before terminations. Missing, rejected,
unhealthy, or stale BMS data cannot cause a normal `passed` result. Review both
thresholds and the physical limits for the DUT; the example values are not an
approval. Continue publishing BMS snapshots through the following rest and
workflow finalization. The registry, operator and report warn if an active
stage with a termination condition has no immediate rest afterward.

The full [unapproved discharge example](../examples/workflows/discharge_terminations.example.json)
also shows a temperature termination, independent critical limits and a 10 s
rest. No BMS condition is needed in a rest stage; configured stage conditions
are forbidden there. `post_sequence_rest_s` remains an alternative when only a
final relaxation period is needed.

### Record final relaxation

Set `workflow_limits.post_sequence_rest_s` to a reviewed number of seconds to
append an inactive measured rest after all configured stages pass, or after a
controlled stop caused by unmet termination at `duration_s` or a SoP fault:

```json
"post_sequence_rest_s": 30.0
```

The default is `0`. A positive value creates an explicit
`post-sequence-rest` stage. Its rows are included in `sequence.csv`, its own
stage CSV and the canonical `session.csv`. Output is disabled throughout the
rest, while acquisition, watchdog and applicable interlocks remain active. The
rest is skipped after an operator stop or failed stage, is bounded by
`max_stage_duration_s`, and counts toward `max_sequence_duration_s`. Keep
CAN/BMS publication active until this rest and workflow finalization complete.

### Enable a long CC, CCCV or CP stage

The normal 295-second limit remains the default. For an approved registered
workflow that genuinely requires a longer active stage, add one field to its
already-approved `workflow_limits`:

```json
"arm_lease_renewal_enabled": true
```

Then set the existing `max_stage_duration_s`, `max_sequence_duration_s` and
stage `duration_s` to the reviewed values. A renewable stage cannot exceed
28,800 seconds (8 hours), and the complete sequence cannot exceed 43,200
seconds (12 hours). These are absolute software ceilings, not recommended
defaults: keep every workflow's approved limits as low as its actual test plan
allows. Keep `watchdog_enabled` set to `true`. No service, client, monitor or
SSE setting is needed. The standalone `nhr9300-run` path intentionally rejects
renewal; start the registered workflow through the 32-bit service.

During the run, inspect `runtime()["workflow"]["arm_lease"]`. Afterward, use
`report.json` and `artifacts.json` as the durable renewal record. Do not infer a
safe final state from client disconnection or SSE EOF.

Example constant-current stage:

```json
{
  "name": "constant-current",
  "type": "constant_current",
  "duration_s": 30.0,
  "mode": "charge",
  "current_a": 2.0,
  "voltage_v": 95.0,
  "power_w": 250.0,
  "voltage_limit_enabled": true,
  "current_limit_enabled": true,
  "power_limit_enabled": false,
  "termination": {
    "field": "voltage",
    "operator": ">=",
    "value": 94.0,
    "relative": false
  }
}
```

This stage reaches its normal termination if measured voltage reaches at least
94 V within 30 seconds. Otherwise the workflow stops at the duration limit and
runs its final rest. Removing `termination` changes the contract: completing
30 seconds becomes the stage success condition.

## 6. Configure a simulator service

A minimal persistent simulator service:

```json
{
  "output_dir": "runs/learning/service-output",
  "event_queue_size": 100,
  "instruments": [
    {
      "id": "sim-1",
      "backend": "simulator",
      "rate_hz": 5,
      "remote_workflow_control": false
    }
  ],
  "workflow_registry": []
}
```

An empty registry means clients cannot start approved workflows. The service can
still provide inventory, configuration, status, acquisition and runtime APIs.

Configuration fields used by the current service:

| Location | Field | Default / meaning |
|---|---|---|
| top level | `output_dir` | `runs`; service acquisition and workflow evidence root |
| top level | `event_queue_size` | `100`; bounded queue per SSE subscriber |
| instrument | `id` | Required unique client-facing instrument ID |
| instrument | `backend` | `ivi` by default; use `simulator` for software-only work |
| instrument | `simulator_initial_state_policy` | `reset_from_profile`; currently the only supported simulator policy |
| instrument | `logical_name` | IVI resource name used by the physical backend |
| instrument | `driver_dll` | Optional explicit IVI driver DLL path |
| instrument | `rate_hz` | `5.0`; requested acquisition rate |
| instrument | `operator_supervised` | False for IVI, true for simulator by default; static interlock input |
| instrument | `primitive_compatibility_control` | False; gates sensitive legacy primitives on IVI |
| instrument | `remote_workflow_control` | False; gates registered workflow preflight/start |
| instrument | `controlled_stop_policy` | Required approved timeout policy for physical remote workflows |
| workflow limits | `post_sequence_rest_s` | `0`; measured final rest after successful stages or a controlled duration/SoP stop |
| registry | `workflow_id` | Required unique selection ID |
| registry | `instrument_id` | Instrument allowed to execute the workflow |
| registry | `profile_path` | Local profile path, relative to service config when not absolute |
| registry | `expected_resource` | Must match the workflow profile |
| registry | `expected_serial_number` | Must match the workflow profile |
| registry | `expected_bundle_digest` | Must match canonical local bundle bytes |
| registry | `approved` | Must be true for the entry to be available |

The listening address is supplied on the command line, not in the JSON:

```powershell
.\.venv32\Scripts\nhr9300-service.exe `
  --config .\runs\learning\service.simulator.json `
  --host 127.0.0.1 `
  --port 9301
```

The service rejects non-localhost hosts. A client for the alternate port uses
`NHRServiceClient("http://127.0.0.1:9301")`.

Start the service in its own console:

```powershell
.\.venv32\Scripts\nhr9300-service.exe `
  --config .\runs\learning\service.simulator.json
```

Expected startup output includes the resolved configuration, listening URL,
instrument ID, backend, sample rate and general acquisition CSV path.

Leave this console open. Use another console for the 64-bit client.

### Stop the service

Use `Ctrl+C` in the service console and allow bounded cleanup to finish. Closing
a normal console often terminates its attached foreground process, but this is
not a substitute for observing controlled service cleanup.

Verify that nothing listens on port 9300:

```powershell
Get-NetTCPConnection -LocalPort 9300 -State Listen -ErrorAction SilentlyContinue |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

No returned object means no matching listener was found at that instant.

## 7. Find the process that owns the service port

```powershell
$listener = Get-NetTCPConnection -LocalPort 9300 -State Listen
$listener | Select-Object LocalAddress, LocalPort, OwningProcess
Get-Process -Id $listener.OwningProcess |
  Select-Object Id, ProcessName, Path
```

If `Get-Process` says the PID no longer exists and a second listener query finds
nothing, the process exited between the two checks. PIDs are observations, not
stable identities across restarts.

Starting a second service on the occupied port should fail with:

```text
OSError: [WinError 10048] Only one usage of each socket address ...
```

The already-running service should keep its PID and listener. Stop the failed
second process, then verify the first service from a client.

## 8. Basic 64-bit client use

```python
import sys
from nhr9300 import NHRServiceClient

print(f"64-bit Python: {sys.maxsize >= 2**32}")

client = NHRServiceClient("http://127.0.0.1:9300")
print(client.instruments())
print(client.configuration())
```

`instruments()` is the live inventory/status view. `configuration()` reports
the service configuration in effect, including backend type, feature flags,
requested rate and evidence paths. Configuration changes require service
restart.

### Connect and inspect acquisition

```python
import time
from nhr9300 import NHRServiceClient

client = NHRServiceClient()
client.connect("sim-1")

before = client.acquisition("sim-1")["sample_count"]
time.sleep(2.0)
after = client.acquisition("sim-1")["sample_count"]

print(f"Samples: {before} -> {after}")
print(client.status("sim-1"))
print(client.measurement("sim-1"))
```

At 5 Hz, approximately ten additional samples over two seconds are expected.
Scheduling and lifecycle boundaries can cause small differences.

### Why `disconnect()` does not make `connected` false

```python
client.disconnect("sim-1")
print(client.instruments())
```

This compatibility method detaches the observer; it does not close the shared
service-owned connection. Therefore `connected` can remain true and the sample
count can continue growing. Stop the service to close its resources.

### Isolate client errors

```python
from nhr9300 import NHRServiceClient
from nhr9300.errors import NHRError

client = NHRServiceClient()

try:
    client.connect("does-not-exist")
except NHRError as exc:
    print(type(exc).__name__)
    print(exc)

print(client.instruments())
```

The bad request should not terminate the service or another instrument's
acquisition.

### Client API quick reference

| Method | Class | Main result / behavior |
|---|---|---|
| `instruments()` | Read | Inventory plus initialized status when available |
| `configuration()` | Read | Effective service settings and evidence paths |
| `status(id)` | Read | Instrument status and setpoints |
| `measurement(id)` | Read | Latest measurement |
| `acquisition(id)` | Read | Collector state, sample count and CSV path |
| `runtime(id)` | Read | Consolidated diagnostic/monitor snapshot |
| `stream(id, stop_event=...)` | Read stream | Compatibility measurement SSE iterator |
| `events(id, stop_event=...)` | Read stream | Typed runtime SSE event iterator |
| `workflows(id)` | Read | Registered workflow summaries and availability |
| `workflow_run(id, run_id)` | Read | Current/persisted workflow run snapshot |
| `connect(id)` | Lifecycle | Initializes service-owned runtime; does not transfer ownership |
| `disconnect(id)` | Lifecycle | Compatibility observer detach; shared resources continue |
| `preflight_workflow(...)` | Workflow control | Synchronous approved workflow preflight |
| `start_workflow(...)` | Workflow control | Asynchronous registered workflow start |
| `stop_workflow(id, run_id)` | Workflow control | Idempotent cooperative-stop request |
| `end_workflow_stage(id, run_id, stage_index)` | Workflow control | Request early completion of the exact active stage |
| `explain_workflow_stage_end(id, run_id, intervention_id, reason)` | Workflow control | Add a reason before evidence finalization |
| `configure_limits(id, limits)` | Primitive compatibility | Programs primitive limits when policy permits |
| `arm(id, duration_s)` | Primitive compatibility | Creates a bounded primitive arm lease |
| `command(id, name, **kwargs)` | Primitive compatibility | Sends a typed primitive command when permitted |
| `start_routine(id, definition)` | Primitive compatibility | Starts the legacy routine API |
| `routine(id)` | Primitive compatibility read | Reads legacy routine state |
| `stop(id)` | Primitive compatibility | Stops the legacy routine, not an approved workflow |

Normal requests use a 10-second client HTTP timeout. Workflow preflight uses a
30-second default and exposes `timeout_s`. SSE streams have no read timeout and
therefore require explicit cancellation/lifecycle management.

## 9. Runtime snapshot

```python
from pprint import pprint
from nhr9300 import NHRServiceClient

client = NHRServiceClient()
pprint(client.runtime("sim-1"))
```

Use runtime when a UI or diagnostic needs one coherent snapshot. Check:

- instrument connection, operating state and enabled/output state;
- measurement value, timestamp and freshness;
- acquisition status, count, rate and CSV path;
- active workflow/run and current stage;
- charge/discharge Ah and Wh;
- external-source availability;
- interlocks, limits and active alerts.

Numeric instrument state `1` means `STANDBY` in the current implementation.
Do not infer electrical isolation solely from a state number or a 0 W command.

## 10. Observe live SSE events

`events()` blocks while waiting for server-sent events. Run it in a worker
thread when the main program must continue:

```python
import threading
import time
from collections import Counter
from nhr9300 import NHRServiceClient

client = NHRServiceClient()
cancel = threading.Event()
received = []


def collect_events(instrument_id: str, stop_event: threading.Event) -> None:
    try:
        for event in client.events(
            instrument_id=instrument_id,
            stop_event=stop_event,
        ):
            received.append(event)
    except Exception as exc:
        # Transport loss is diagnostic information, not safe-state proof.
        received.append({"event": "client_error", "error": str(exc)})


worker = threading.Thread(
    target=collect_events,
    args=("sim-1", cancel),
    name="nhr-events-sim-1",
    daemon=True,
)
worker.start()

time.sleep(5.0)
cancel.set()
worker.join(timeout=5.0)

if worker.is_alive():
    raise RuntimeError("SSE worker did not stop within 5 seconds")

counts = Counter(item.get("event", "unknown") for item in received)
print(counts)
```

Important details:

- instantiate the cancellation event with `threading.Event()`;
- iterate over `client.events(...)`; it is not one event per call;
- call `set()` during cleanup;
- use a bounded `join()` and verify `is_alive()`;
- treat measurement/interlock/limit/workflow repetition as expected live state;
- if the stream reports dropped events, refresh `runtime()`;
- use reports and CSVs, not SSE history, as the durable record.

## 11. Register an approved simulation workflow

Clients cannot send profile files to the service. The service configuration
references a local immutable bundle:

```json
{
  "output_dir": "runs/learning/registered-output",
  "event_queue_size": 100,
  "instruments": [
    {
      "id": "sim-l3",
      "backend": "simulator",
      "rate_hz": 5,
      "remote_workflow_control": true
    }
  ],
  "workflow_registry": [
    {
      "workflow_id": "learning-rest",
      "instrument_id": "sim-l3",
      "profile_path": "learning-rest.json",
      "expected_resource": "sim-l3",
      "expected_serial_number": "SIM-9300",
      "expected_bundle_digest": "sha256:REPLACE_WITH_COMPUTED_DIGEST",
      "approved": true
    }
  ]
}
```

Path rules:

- a relative registry `profile_path` is resolved relative to the service
  configuration file;
- `output_dir` is optional and defaults to `runs`; a relative value follows the
  service process working directory;
- use absolute output paths for qualification sessions when ambiguity is not
  acceptable.

`remote_workflow_control` defaults to false. Setting it true makes this
registered control class available; it is not network authentication and does
not approve arbitrary commands.

### Compute and inspect the bundle digest

```python
from pathlib import Path
from nhr9300 import WorkflowBundle

bundle = WorkflowBundle.load(
    Path("runs/learning/learning-rest.json"),
    hardware=False,
)

print(bundle.digest)
print(bundle.files.keys())
print(bundle.source_paths)
```

The logical bundle normally contains `workflow.json` even if the source file is
named `learning-rest.json`. Referenced profile CSVs appear under their canonical
logical names. `source_paths` retains the mapping to disk.

The digest covers the canonical manifest of all bundle bytes. JSON whitespace,
CSV line endings or any value change can change it. Copy the computed value into
`expected_bundle_digest`, then restart the service.

The digest does not include the registry's `expected_resource` or
`expected_serial_number`; those are separate identity gates. It also does not
mean that engineering approved the content.

### Confirm registry availability

```python
from pprint import pprint
from nhr9300 import NHRServiceClient

client = NHRServiceClient()
for workflow in client.workflows("sim-l3"):
    pprint(workflow)
```

Before preflight, confirm:

- the expected `workflow_id` and `instrument_id`;
- `available` is true and `error` is null;
- the returned digest matches the locally reviewed bundle;
- the profile/test description and stage count are expected.

## 12. Understand all digest failures

### Wrong digest sent by the client

```python
from nhr9300 import NHRServiceClient
from nhr9300.errors import NHRError

client = NHRServiceClient()
workflow = client.workflows("sim-l3")[0]

try:
    client.preflight_workflow(
        instrument_id="sim-l3",
        workflow_id=workflow["workflow_id"],
        bundle_digest="sha256:" + "0" * 64,
    )
except NHRError as exc:
    print(exc)
```

Expected error: `Client bundle digest does not match the registry`.

### Bundle changed after service startup

If any bundle file changes after startup, preflight/start rejects it with
`Workflow bundle changed after service startup; restart required`.

Recovery sequence:

1. stop editing and review the new exact files;
2. compute the new bundle digest;
3. update `expected_bundle_digest` in service configuration;
4. stop the service cleanly;
5. restart it with that configuration;
6. compare client and registry digests;
7. repeat preflight.

Never bypass drift protection by reusing a previous digest.

## 13. Preflight a registered workflow

```python
from pathlib import Path
from nhr9300 import NHRServiceClient, WorkflowBundle
from nhr9300.errors import NHRError

instrument_id = "sim-l3"
workflow_id = "learning-rest"

bundle = WorkflowBundle.load(
    Path("runs/learning/learning-rest.json"),
    hardware=False,
)
client = NHRServiceClient()

registry_items = client.workflows(instrument_id)
workflow = next(
    item for item in registry_items if item["workflow_id"] == workflow_id
)

if workflow["bundle_digest"] != bundle.digest:
    raise NHRError("Local reviewed bundle does not match service registry")

preflight = client.preflight_workflow(
    instrument_id=instrument_id,
    workflow_id=workflow_id,
    bundle_digest=bundle.digest,
    timeout_s=30.0,
)

if not preflight["passed"]:
    raise NHRError(preflight.get("error") or "Preflight failed")

print(preflight["preflight_id"])
print(preflight["report_path"])
print(preflight["checks"])
```

Preflight is complete when the call returns. It proves the checks recorded in
that preflight report, including final safe-state verification. It does not
prove that a CC stage reaches voltage, that a dynamic CSV behaves correctly or
that the complete workflow will pass.

## 14. Start and wait for a workflow

The following reusable helper polls an asynchronous run without hiding failures:

```python
import time
import uuid
from nhr9300 import NHRServiceClient

TERMINAL_STATES = {"passed", "stopped", "failed", "interrupted"}


def wait_for_terminal(
    client: NHRServiceClient,
    instrument_id: str,
    run_id: str,
    timeout_s: float,
    poll_s: float = 0.5,
) -> dict:
    deadline = time.monotonic() + timeout_s
    while True:
        snapshot = client.workflow_run(instrument_id, run_id)
        if snapshot["state"] in TERMINAL_STATES:
            return snapshot
        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"Client stopped waiting for run {run_id}; "
                "the service run may still be active"
            )
        time.sleep(poll_s)


client = NHRServiceClient()
workflow = client.workflows("sim-l3")[0]

run = client.start_workflow(
    instrument_id=workflow["instrument_id"],
    request_id=str(uuid.uuid4()),
    workflow_id=workflow["workflow_id"],
    bundle_digest=workflow["bundle_digest"],
    operator_acknowledgement="",
)

terminal = wait_for_terminal(
    client,
    instrument_id=workflow["instrument_id"],
    run_id=run["run_id"],
    timeout_s=120.0,
)

print(terminal["state"])
print(terminal["report_path"])
print(terminal["final_safe_state"])
```

Use a new UUID for a new requested run. Reusing the same request UUID and bundle
is an idempotent retry and should return the original run rather than create a
duplicate.

The simulator does not require an operator acknowledgement. Physical workflow
start requires `SUPERVISED_WORKFLOW_READY` plus independent per-run
authorization; the string is a software gate, not the authorization itself.

## 15. Request cooperative stop correctly

Stop while the run is active, then poll. Do not wait for natural completion and
call stop afterward if the goal is to test cooperative stop.

```python
import time
from nhr9300 import NHRServiceClient

client = NHRServiceClient()
instrument_id = "sim-l4"
run_id = "REPLACE_WITH_ACTIVE_RUN_ID"

before = client.workflow_run(instrument_id, run_id)
print("Before stop:", before["state"])

first = client.stop_workflow(instrument_id, run_id)
second = client.stop_workflow(instrument_id, run_id)
print("First request:", first["state"])
print("Repeated request:", second["state"])

run = client.wait_workflow(instrument_id, run_id, timeout_s=60.0)

print("Terminal state:", run["state"])
print("Final safe state:", run["final_safe_state"])
print("Report:", run["report_path"])
```

Both stop calls can return `stop_requested` because cleanup is asynchronous.
That is expected and demonstrates idempotence. Terminal `stopped` confirms that
the service completed the cooperative-stop lifecycle; then inspect the report's
safe-state evidence.

Do not substitute:

- `client.disconnect()`, which is observer detach;
- `client.stop()`, which targets the legacy primitive routine API;
- killing the client process, which does not own the workflow.

For normal application code, the combined helper is shorter:

```python
run = client.stop_and_wait_workflow(
    instrument_id, run_id, timeout_s=60.0, poll_interval_s=0.5
)
```

A `NHRWorkflowTimeout` never sends an implicit stop request.

## 16. Recover after a client closes or times out

Workflow execution belongs to the service. If the client disappears:

1. start a new client process;
2. query `runtime(instrument_id)`;
3. obtain the known `run_id` from the original response/log or active runtime;
4. query `workflow_run(instrument_id, run_id)`;
5. resume observation or request `stop_workflow()` if authorized;
6. wait for a terminal state and inspect the report.

A client-side polling timeout deliberately does not send a stop request. The
exception message in the example helper makes this explicit.

After a service restart, persisted non-terminal runs can become `interrupted`.
A successful recovery preflight is required before a new start when the service
reports that condition.

## 17. Understand the generated files

Typical service output can include:

```text
output_dir/
  surveillance/
    sim-l3/
      acquisition_<timestamp>.csv       continuous service surveillance
  workflow-preflights/
    preflight-.../
      report.json                        preflight evidence
      artifacts.json                     labeled preflight evidence
      measurements/
        preflight.csv                    preflight-scoped measurements
  workflow-runs/
    <run-id>/
      run-state.json                     durable lifecycle snapshot
      report.json                        terminal workflow report
      artifacts.json                     labeled workflow evidence
      session-evidence.json              finalized canonical manifest
      measurements/
        session.csv                      canonical run-scoped measurements
        sequence.csv                     stages plus post-sequence rest
        stages/
          01-<stage-name>.csv            stage-specific measurements
```

Exact filenames are reported by the software. Do not select evidence solely by
directory ordering.

Why multiple general CSVs may appear:

- preflight can connect and clean up;
- workflow startup/cleanup changes acquisition ownership;
- final safe-state verification performs a service-owned reconnect;
- general acquisition can restart after the workflow ends.

The general CSV may therefore continue growing after terminal `stopped` or
`passed`. Determine workflow activity from `workflow_run()`/`runtime()`, and use
the files referenced by the terminal report for workflow evidence.

`preflight.csv` belongs to its `workflow-preflights/<id>` directory. General
surveillance files remain separate even when a reconnect rotates one during a
preflight or workflow cleanup.

### Reconcile a terminal report

For every run, verify at least:

- `workflow_id`, `bundle_digest`, instrument identity and run ID;
- accepted, started and ended timestamps;
- terminal state/outcome and termination reason;
- stage count and completed/failed stage;
- sequence and per-stage sample statistics;
- directional charge/discharge Ah and Wh;
- requested limits and their readback;
- `final_safe_state` or equivalent verified safe cleanup;
- file paths and hashes for referenced evidence.

Start with the report's `artifact_manifest_path`. Its `artifacts.json` labels
each known file as `report`, `workflow_profile`, `workflow_dynamic_profile`,
`workflow_sequence` or `workflow_stage` and includes identity, size and hash.

If a report says PASS with an impossible initial voltage, near-zero duration or
zero samples/energy for an active stage, treat it as suspect even though its
state is `passed`.

## 18. Run the read-only monitor

With the service running, start the monitor in the 64-bit environment:

```powershell
.\.venv64\Scripts\nhr9300-monitor.exe --instrument-id sim-1
```

Open `http://127.0.0.1:9400`. The monitor presents runtime state and has no NHR
control authority. Closing it does not stop the service or workflow.

Both service and monitor are designed for localhost. The service has no network
authentication boundary; do not expose port 9300 to another host.

## 19. Primitive compatibility API

The older primitive endpoints include limits, arm, command, routine start and
routine stop. They are useful for controlled migration and simulator
development, but they are not the preferred remote hardware workflow path.

For a physical IVI instrument they are denied unless the local service config
explicitly contains:

```json
{
  "primitive_compatibility_control": true
}
```

The default is false. The flag is evaluated at service startup and visible in
`configuration()`. It is neither authentication nor approval. On the simulator,
primitive operations remain available for development under the current
contract.

Prefer the immutable workflow registry for repeatable remote execution. It
prevents clients from supplying arbitrary profiles, setpoints or limits.

## 20. Physical workflow preparation — no energizing

This section stops at validation/preflight unless a separately authorized and
supervised run is underway.

### Service configuration requirements

A physical instrument entry needs the reviewed resource, remote workflow flag
and approved controlled-stop policy. Conceptual shape:

```json
{
  "id": "nhr-reviewed-id",
  "backend": "ivi",
  "logical_name": "REPLACE_WITH_DISCOVERED_RESOURCE",
  "rate_hz": 5,
  "operator_supervised": false,
  "primitive_compatibility_control": false,
  "remote_workflow_control": true,
  "controlled_stop_policy": {
    "timeout_s": "REPLACE_WITH_REVIEWED_VALUE",
    "approved": true,
    "profile_name": "REPLACE_WITH_APPROVED_POLICY_NAME"
  }
}
```

Do not copy simulator identities, example limits or placeholder timeouts into a
physical configuration. `operator_supervised` must reflect the current bench
condition: keep it false without an operator, and set it true only for a
supervised, explicitly authorized session. Configuration changes require a
service restart.

### Preflight-only standalone command

After confirming the exact reviewed local profile and bench identity:

```powershell
$env:NHR9300_RESOURCE = "REPLACE_WITH_DISCOVERED_RESOURCE"
$env:NHR9300_WORKFLOW_ACK = "SUPERVISED_WORKFLOW_READY"
.\.venv32\Scripts\nhr9300-run.exe --hardware --preflight-only `
  --profile .\path\approved-workflow.local.json
```

Keep `--preflight-only` until the separate physical-run gate is explicitly
approved. Passing software tests or simulator exercises does not remove this
gate.

### Before any authorized physical start

Confirm and record:

- correct instrument logical name, resource, serial and calibration status;
- no other service/process owns the resource;
- approved exact bundle digest and no file drift;
- approved safety limits and readback;
- approved controlled-stop timeout and stop procedure;
- output and watchdog initially off;
- fresh measurements and acceptable interlocks;
- operator name/acknowledgement and emergency-stop access;
- evidence output directory is local, writable and identified;
- CAN/external sources required by the workflow are configured and fresh;
- independent recovery path if the client, service or communication fails.

## 21. Diagnostic playbook

### Service unavailable or connection refused

1. Check whether the service console is still running.
2. Query the listener and owner PID.
3. Confirm the client URL matches the configured `listen_url`.
4. Confirm localhost/firewall policy was not changed.
5. Read the service console error before restarting.

```powershell
Get-NetTCPConnection -LocalPort 9300 -State Listen -ErrorAction SilentlyContinue
Get-Process | Where-Object { $_.ProcessName -match 'python|nhr9300' } |
  Select-Object Id, ProcessName, Path
```

Safety note: if a physical workflow was active, a lost HTTP connection does not
prove it stopped. Use the independent bench stop/recovery procedure.

### Port 9300 already in use

Find `OwningProcess`, inspect its path and determine whether it is the intended
service. Do not kill an unknown process by guessing. If it is the valid service,
use it or stop it cleanly from its console.

### Wrong Python bitness

```powershell
python -c "import struct,sys; print(struct.calcsize('P')*8, sys.executable)"
```

The physical service requires the 32-bit IVI-compatible interpreter. Client and
monitor normally use 64-bit Python.

### Unknown instrument

- compare spelling/case with `client.instruments()`;
- inspect `client.configuration()`;
- confirm the intended config file was printed at service startup;
- restart after editing configuration.

### Workflow missing or unavailable

```python
for item in client.workflows("sim-l3"):
    print(item["workflow_id"], item["available"], item["error"])
```

Check registry approval, instrument mapping, resolved profile path, embedded
profile approvals, identity and startup digest.

### Digest mismatch

Compare three values: locally computed `bundle.digest`, service
`workflows()[...]["bundle_digest"]`, and configured
`expected_bundle_digest`. If files changed after startup, restart only after
reviewing them and updating the expected digest.

### `connected` remains true after `disconnect()`

Expected compatibility behavior. The shared connection belongs to the service.
Use runtime and service shutdown semantics, not observer detach, to reason about
resource ownership.

### Sample count or CSV keeps growing after client exit

Expected while service acquisition remains active. Confirm active workflow
separately with `runtime()` and `workflow_run()`.

### Stop returns `stop_requested`

Expected intermediate state. Poll the run until a terminal state. Repeating the
same stop request is safe and idempotent.

### Too many CSV files

Identify each file through its report/path and lifecycle. Expect general service
acquisition, sequence, per-stage and rotated acquisition files. A growing
general CSV is not a running-workflow indicator.

### Simulator initial voltage

The service currently exposes one deliberate policy: `reset_from_profile`.
Before each registered simulated preflight/run it disconnects the simulated
runtime, resets voltage/counters from `simulation_initial_voltage_v`, then
reconnects. Confirm the policy in `configuration()` and the selected/actual
voltage in `report["simulator_initial_state"]`.

### Windows access denied for `run-state.json.tmp`

This can occur in a synchronized OneDrive directory. Preserve the failed report
and console error; do not relabel the run as PASS. Move future session output to
an approved local non-synchronized directory, verify write/replace access, then
repeat the complete preflight/run with a new run ID.

### SSE stops or reports dropped events

- inspect the worker exception and whether cancellation was requested;
- query `runtime()` for a fresh full snapshot;
- reconnect the observer if appropriate;
- do not reconstruct durable evidence from an incomplete SSE stream;
- do not infer workflow termination from SSE EOF.

### Measurement is stale or unavailable

- inspect connection/acquisition state and last error in runtime;
- compare timestamps and requested acquisition rate;
- verify that preflight or reconnect is not temporarily rotating acquisition;
- fail closed for any control decision that requires a fresh measurement.

### Workflow is `interrupted`

Inspect the persisted run state and service startup logs. Confirm physical safe
state independently. Complete the required recovery preflight before starting a
new workflow; do not simply delete evidence or reuse the old request ID.

### External sources say `inactive`, unsafe or stale

`inactive` means no workflow rule is currently active; it does not mean an
available source is safe. Before preflight/start, publish a complete fresh
snapshot for every required source and wait any approved stability duration.
An unsafe, rejected, missing or stale required value fails closed. During a
workflow it requests controlled stop and remains latched until workflow end.
Inspect `client.interlocks()`, the terminal run and `report.json`; do not infer
safe state from a recovered CAN value or SSE EOF. The complete publication and
rule contract is consolidated in section 26 below.

## 22. Safe exception handling pattern

```python
from nhr9300 import NHRAPIError, NHRServiceClient, NHRTransportError

client = NHRServiceClient()

try:
    snapshot = client.runtime("sim-1")
except NHRAPIError as exc:
    print(f"Service rejected the request ({exc.status}): {exc}")
except NHRTransportError as exc:
    print(f"Transport failed: {exc}")
    print("Instrument/workflow state is unknown; verify independently")
else:
    print(snapshot)
```

The exact low-level transport exception can vary. Preserve its traceback in
diagnostic logs. Never place a blanket `except Exception: pass` around a start,
stop or safe-state verification.

## 23. Shutdown checklist

### Simulator session

1. Wait for terminal workflow state or request stop and poll terminal.
2. Record report path and final safe state.
3. Stop SSE workers with bounded joins.
4. Use operator action `10 Controlled shutdown`, or stop an attached service
   with `Ctrl+C`, and let cleanup finish.
5. Verify port 9300 no longer listens.
6. Archive the intended report and its referenced evidence.

### Physical session

In addition to the approved bench procedure:

1. verify terminal run state and final safe-state readback;
2. independently confirm output and watchdog state at the bench;
3. preserve all errors and recovery actions;
4. stop the service through controlled shutdown;
5. confirm instrument/resource ownership was released;
6. archive the exact bundle, configuration, report and referenced CSVs;
7. treat any unresolved contradiction as a failed/incomplete session.

## 24. Quick operating checklists

### Profile-development loop

1. Copy/create simulation-only profile.
2. Review limits, duration and termination semantics.
3. Run `nhr9300-run --simulate`.
4. Inspect report, sequence CSV and stage CSVs.
5. Correct the profile and rerun with new evidence.
6. Only after review, compute/register the immutable bundle for service use.

### Registered service workflow

1. Compute local bundle digest.
2. Configure registry identity, path, digest and approval.
3. Enable remote workflow control for the intended instrument.
4. Start/restart service and inspect `configuration()`.
5. Confirm workflow availability and digest.
6. Run synchronous preflight and require `passed`.
7. Start with a unique request UUID.
8. Observe runtime/SSE and poll the run.
9. If stopping, request once or repeatedly, then poll terminal.
10. Reconcile report and CSV evidence.

### Diagnostic minimum dataset

When reporting a problem, capture:

- exact command and interpreter path/bitness;
- package/revision and service config path;
- service startup/log output;
- instrument and workflow IDs, bundle digest and run/preflight ID;
- listener PID/port state;
- `configuration()`, `instruments()` and relevant `runtime()` snapshot;
- complete exception type/message/traceback;
- terminal report and the names/sizes of referenced files;
- whether the path is local or synchronized;
- whether the scenario was simulator, preflight-only or physical hardware.

Never include secrets or unrelated proprietary data in a support bundle.

## 25. Use the guided operator console

The console joins the service, monitor, workflow selection, preflight and
recovery into one menu. It does not send a command on entry and cannot approve
a profile or authorize a physical run.

```powershell
nhr9300-operator `
  --config .\service.hardware.local.json `
  --instrument-id YOUR_ID `
  --service-python .\.venv32\Scripts\python.exe
```

For simulation, use the repository exercise:

```powershell
.\.venv64\Scripts\nhr9300-operator.exe `
  --config .\examples\operator-simulation\service.json `
  --instrument-id sim-operator
```

Typical sequence:

1. select a locally registered workflow;
2. prepare and review the exact digest change before typing `APPLY`;
3. launch or join the service (`CONNECT` is required before a new service can
   connect configured instruments);
4. run preflight and inspect every result;
5. start only after the separate run authorization, using the required
   acknowledgement;
6. observe status, request cooperative stop when needed, and wait for terminal
   finalization;
7. recover the request journal before starting another run.

Action `11 End current stage early` sends the request immediately, then asks
for a short reason. It applies to the displayed active measurement step only.
The service completes the stage's standby/disable steps and verifies the
output is disabled in an inactive state before starting the next stage. Acquisition continues through the
remaining sequence, including rest. The request does not bypass interlocks or
replace the independent bench stop. A transition failure fails the run rather
than starting the next stage.

The reason prompt can be left blank; the request already contains the durable
default reason `Operator requested early stage end`. A detailed reason must be
sent before the report is finalized. The run can finish as `passed`, while
`operator_intervention` and `operator_interventions` in the report and run
snapshot identify the early completion, whether it was applied, and its reason.
If a request arrives after the active step has ended, it is marked
`not_applied`; it never affects the next stage.

The runner rejects `--instrument-id` before showing the menu unless the exact
ID is present in the selected configuration. Action `10` is distinct from
observer detach: it stops and finalizes an active workflow, requires the exact
`CONTROLLED_SERVICE_SHUTDOWN` acknowledgement, asks the service to close every
configured instrument safely, waits for port 9300 to close, and stops the HMI
process only when that process was launched by the same runner. A joined HMI
is left running because the runner does not own it.

The console never restarts a shared service automatically. `Q`, EOF and Ctrl+C
detach only the console: the service, monitor and any workflow remain alive.
Logs and the uncertain-start journal are stored in `operator-logs` beside the
configuration. Do not delete an unresolved journal; recovery reuses the same
request UUID so a lost start response cannot silently create a duplicate.

In the HMI, external interlocks show their value, condition, age and state;
numeric margin is intentionally omitted. A retained trigger remains visible.
`operator_supervision` is a static configuration declaration, not a sensor or
presence heartbeat, so it is labeled as configuration and has no displayed
age.

## 26. Publish CAN/BMS external snapshots

At startup, verify capabilities rather than inferring them from the package
version:

```python
from nhr9300 import NHRServiceClient

client = NHRServiceClient("http://127.0.0.1:9300")
configuration = client.configuration()
assert configuration["contracts"]["external_snapshot"] == "1.0"
assert "external_snapshot_publication" in configuration["capabilities"]
```

Publish from a dedicated bounded forwarding worker, never from the CAN receive
thread. The public helper owns sequence and retry state for one source:

```python
from nhr9300 import ExternalSnapshotPublisher, NHRTransportError

publisher = ExternalSnapshotPublisher(
    client, "nhr-reviewed-id", "bms-main", timeout_s=0.5
)

try:
    publisher.publish(
        timestamp_utc=decoded_sample.timestamp_utc,
        health="ok",
        signals={
            "pack_voltage_v": decoded_sample.pack_voltage_v,
            "max_cell_temperature_c": decoded_sample.max_cell_temperature_c,
            "hv_permissive": decoded_sample.hv_permissive,
        },
    )
except NHRTransportError:
    # Retry this exact pending payload before accepting a newer sequence.
    publisher.retry_pending()
```

Use one publisher and one forwarding worker per `source_id`. The source ID is
1-64 letters, digits, dots, underscores or hyphens. A snapshot contains exactly
`sequence`, UTC `timestamp_utc`, `health` and a complete `signals` object.
Values are finite JSON numbers or booleans. Use the oldest contributing source
timestamp when one snapshot combines messages. Set `health="ok"` only when
required messages are current, decoding is valid and the complete signal set is
available. The service bounds accidental publisher growth to 32 tracked
sources, 256 signals per snapshot and 262144 bytes per JSON request; these are
resource guards, not authentication.

Sequence numbers strictly increase. A lost response requires an idempotent
retry of the exact same sequence and payload. Reusing a sequence with different
data, publishing out of order, invalid values, unhealthy state or a timestamp
more than one second in the future fails the source closed. A publisher restart
reads `client.interlocks(instrument_id)` and resumes above the last accepted
sequence.

Rules are reviewed inside the workflow JSON and therefore covered by the bundle
digest:

```json
"external_interlocks": [
  {
    "rule_id": "pack_voltage_window",
    "source_id": "bms-main",
    "signal": "pack_voltage_v",
    "comparison": "range",
    "minimum": 72.0,
    "maximum": 100.8,
    "unit": "V",
    "applies": "both",
    "max_age_s": 0.5,
    "stability_duration_s": 0.2
  },
  {
    "rule_id": "bms_hv_permissive",
    "source_id": "bms-main",
    "signal": "hv_permissive",
    "comparison": "equals",
    "expected": true,
    "unit": "boolean",
    "applies": "both",
    "max_age_s": 0.5
  }
]
```

Comparisons are inclusive and may be `minimum`, `maximum`, `range` or boolean
`equals`. `applies` is `pre_start`, `runtime` or `both`. Stability delays only
the assertion of a safe permissive; an unsafe runtime value is not debounced.
Runtime violations latch until the workflow ends.

Integration lifecycle:

1. start CAN capture/decoding and the forwarding worker;
2. publish a complete snapshot and confirm `interlocks()`;
3. preflight/start the registered workflow and retain `run_id`;
4. keep publication active while observing `runtime()` or events;
5. on intentional shutdown, stop and wait for a terminal NHR run before ending
   publication and CAN capture.

API failures expose stable `NHRAPIError.code` values. Branch on the code, not
the human-readable message: `policy_rejected`, `interlock_unsafe`,
`state_conflict`, `invalid_request`, `request_failed` or `internal_error`.
An approved workflow may opt into the M6 SoP power ceiling. An external snapshot
alone never enables that control: the registered workflow must contain
`sop_control`, both directional signals must be fresh before start, every active
stage must enable its power channel, and `post_sequence_rest_s` must be positive.
The 1 Hz controller can lower or restore the operating power channel within the
approved stage/workflow/NHR ceilings. `runtime().effective_power_limits` reports
the active applied ceiling. A zero, invalid or stale SoP, or a positive value
below the reviewed minimum for the configured cycles, sends the run to final
rest and produces a `stopped` report with `sop_control` evidence. It cannot
authorize a new run or reset an external safety interlock.

`sop_control` defaults to positive watts for both source signals. For a BMS
publishing negative charge and positive discharge power in kW, set
`"unit": "kW"`, `"charge_value_sign": "negative"` and
`"discharge_value_sign": "positive"`. A value with the wrong sign is invalid.

The optional `sop_control.scaling_factor` multiplies both directional SoP values
after normalization to watts. It must be greater than zero and at most one,
and defaults to `1.0`. When the BMS reports pack-level SoP for a four-module
series pack, use `0.25` for one module, `0.5` for two, or `0.75` for three.
For example, a discharge SoP of 100 kW becomes 25 kW with `0.25`.

`min_charge_w` and `min_discharge_w` are in watts at the DUT. The controller
uses the scaled SoP for these thresholds and for the operating power ceiling.
The approved stage, workflow and NHR ceilings still apply in full. The
report records the raw source value, `normalized_w` before scaling, and
`scaled_w` after scaling.

The measurement CSV records the controller's latest scaled SoP in
`sop_scaled_w` while charge or discharge is enabled under SoP control.
The value is positive for charge and negative for discharge to match the
measured power convention. The field is blank when no SoP limit is active.
`setpoint_power_w` records the instrument's power setpoint magnitude, which
can be lower than the scaled SoP magnitude.
CAN-PY carries these fields into a merge as `nhr_sop_scaled_w` and
`nhr_setpoint_power_w`.

## 27. Consume finalized evidence

Four lifetimes are independent: the workflow, continuous service surveillance,
run-scoped recording, and the service process. Consequently,
`runtime.acquisition.evidence_path` is a live surveillance CSV that can keep
growing or rotate after a workflow. It is not the file for a final merge.

The run API returns a `recording` object. A consumer must require a terminal
workflow state and `recording.finalized == true`. `finalized` is asserted only
after CSV closure, final safe-state verification, hashing and atomic manifest
persistence. The nonterminal `finalizing` state is evidence work, not another
energizing step.

Each manifest file has `role`, absolute `path`, `size_bytes` and `sha256`. Use
the `session_measurements` role for the run CSV; do not guess by filename.
Finalized does not mean passed: a controlled stop or failed test may have
complete evidence. Conversely, a passed sequence may have a recording failure.

CAN-PY or another consumer should:

1. retain the NHR `run_id` with its own provenance;
2. poll the exact run to terminal and require finalized recording;
3. read the manifest and verify instrument/run identity, size and SHA-256;
4. check UTC coverage, overlap and clock assumptions;
5. create a separate derived merge and preserve every source if the merge
   fails, is empty or has no overlap.

On service crash, an unfinished run is recovered as `interrupted` with
unfinalized evidence. Files remain diagnostic input; no automatic repair or
merge is implied.

## 28. Current known limitations and references

- The simulator supports only `reset_from_profile`; intentional state
  preservation between workflows is not supported.
- Windows/OneDrive locking is retried for a bounded interval, but persistent
  locks fail closed; prefer a verified local evidence path.
- `disconnect()` is a deprecated compatibility detach, not service shutdown.
- Workflow stop is asynchronous; wait after `stop_requested`.
- SSE is bounded live observability and can contain gaps; it is not the audit
  record.
- Primitive compatibility control is a migration flag, not access control.
- The localhost service and monitor have no network authentication boundary.
- The October 8 candidate campaign is accepted within its defined scopes.
  General physical 1 Hz response, rapid-fall tracking and maximum-duration
  performance remain unqualified; release publication is still pending. See
  the [audit closeout](../archives/audit/v0.3.0/V0_3_0_AUDIT_CLOSEOUT.md) and `VALIDATION.md`.

Use [Architecture and design](ARCHITECTURE.md) for ownership and rationale,
[Validation status and plan](VALIDATION.md) for evidence boundaries and future
work, and the colocated `README.md` files under `examples/` for example-specific
instructions.


## 29. Audit corrections on dev — October 6, 2026

These corrections are isolated on `dev` pending stable-checkout/release review.
Use the current `NHRServiceClient`: it supplies the required JSON Content-Type
and loopback Host automatically. Foreign browser Origins and Hosts are refused.
Service and monitor listeners support `127.0.0.1` / `localhost` (IPv4); `::1`
is explicitly rejected. Profile approvals, watchdog/supervision fields and
channel flags must be actual Booleans; physical values must be finite numbers.

Once controlled shutdown begins, new control operations are rejected. Wait for
the shutdown result; a closed manager cannot reopen itself for a new workflow.

The optional instrument setting `backend_call_timeout_s` defaults to 10 seconds.
Choose it against supported driver latency; it is separate from the reviewed
controlled-stop fallback threshold. After a backend timeout the service reports
worker fencing and unknown output state. Do not retry active commands or try an
automatic reconnect. Apply the independent bench stop/watchdog procedure and
verify the bench before restarting the service. The software timeout is not
proof that electrical output has stopped. No physical driver-loss campaign was
executed during these corrections.

For resolution/test evidence, see [Audit corrections](../archives/audit/v0.3.0/V0_3_0_AUDIT_CORRECTIONS.md).


The October 8 follow-up also decouples snapshot acknowledgement from the
facade/COM lock; validation and fault latching complete synchronously before
receipt. The candidate `eb824d7` passed 279 software tests (2 hardware skips)
and the scoped nine-run physical campaign. Preserve the retained limitations
in the [closeout](../archives/audit/v0.3.0/V0_3_0_AUDIT_CLOSEOUT.md) when interpreting those results.
