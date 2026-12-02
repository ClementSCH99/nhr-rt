# Release notes

## Unreleased — Phase 3

- M1 adds `nhr9300-bench`, a local web launcher for CAN-only, NHR-only and
  combined observation. It selects one cycler per session, saves the
  operator context, and displays source availability, measurements and
  selected-cycler capabilities.
- `nhr9300-can-feed` runs CAN-PY reception and DBC decoding in a separate
  process. See the [bench simulator guide](examples/bench-simulation/README.md)
  for configuration, launch controls and file locations.

## v0.3.0 — 2026-10-15

Expansion Phase 2 brings registered remote workflows, service-owned safety and
evidence, live observability and workflow-scoped external power ceilings.

### Delivered

- The 32-bit service owns IVI-COM, acquisition, workflows and cleanup; 64-bit
  clients launch approved registered bundles by workflow ID and digest.
- Versioned HTTP APIs, idempotent start/stop, per-instrument exclusivity,
  interrupted-run recovery and bounded observer queues/SSE.
- Read-only Monitor, renewable service-owned arm leases, capability manifests,
  ordered normal terminations and operator early-stage completion.
- Finalized run-owned recording with session/sequence/stage CSVs and hashes.
- Decoded external interlocks with atomic fault latching and controlled-stop
  policy; dynamic SoP ceilings for CC, CCCV, CP and CSV workflows, including
  terminal rest for low, zero or stale SoP.
- Deep-audit corrections for persistence failures, uncertain hardware state,
  shutdown admission, numeric/Boolean validation, captured-byte bundles,
  local HTTP admission, acquisition freshness, streamed evidence and bounded
  backend waits. Snapshot receipts no longer wait for the facade/COM lock.

### Compatibility and limits

- Legacy read APIs remain available. Registered workflows are the normal
  physical-control path; legacy primitive control retains its explicit gate.
- Profile approval/channel/supervision values must be actual Booleans;
  quantities must be finite. Local control requires JSON and trusted loopback
  Host/Origin. Service and Monitor listeners support IPv4 loopback.
- CLI and service share workflow execution/report semantics. Actual hardware
  identity is under `identity`; profile resource is under `resource`.
- Backend calls have a finite wait (default 10 s). A timeout fences subsequent
  active commands; it cannot interrupt an already executing COM call or prove
  output-off. Independent watchdog/bench-stop protection remains required.
- Physical acceptance is scoped to the recorded configuration/campaign.
  Synthetic sources do not qualify the entire CAN/BMS or isolation chain.
  General electrical response bounds, deterministic 1 Hz SoP tracking, NHR
  thermal sensor-chain qualification and 8/12-hour physical capacity are not claimed.
- M6.5 BMS-requested charge current is excluded from this release phase.

### Provenance

The physically accepted code is `eb824d7`, with nine scoped runs on NHR 79503.
Package preparation changes its version metadata and service banner, with no
change to regulation, safety limits or workflow behavior. Audit records are in
[archives/audit/v0.3.0](archives/audit/v0.3.0/README.md), and the immutable
[physical evidence session](archives/validation/2026-10-08-v030/README.md)
retains code, configurations, measurements, CAN captures and checksums.
Current validation and package-check results are in
[docs/VALIDATION.md](docs/VALIDATION.md).

## v0.2.0 — historical release

Initial expansion baseline and refactor acceptance are indexed in the
[archive registry](archives/README.md).
