# Phase 3 contract — NHR-RT and CAN-PY

The goal for v0.4.0 is to prepare, monitor and complete a test on one
cycler from a local web interface, with CAN and NHR data ready for
post-processing.

The interface orchestrates the operator session. CAN-PY owns CAN acquisition
and its files. NHR-RT owns the cycler, workflows, protections and final-state
verification.

## v0.4.0 scope

| Feature | Contract |
| --- | --- |
| Bench access | One entry point opens the local web interface. CAN-PY and NHR-RT can be used independently or together. The operator can select one cycler at a time, access existing configurations and information, and view the selected NHR's configuration and capabilities. |
| Live monitoring | The NHR view displays at least voltage, current and power. The CAN view shows the latest received value and freshness of each signal published by CAN-PY. The operator can choose signals to plot, zoom, navigate in time and read values at the cursor. Both sources use a common time reference when active together. |
| SoP visibility | When SoP is active, the interface displays the BMS limit in the active direction, the setpoint requested by the workflow, the setpoint applied to the NHR and the actual measurement. It indicates when SoP constrains the cycler. |
| CAN and NHR captures | The operator can monitor each source without starting a manual capture, start and stop captures independently, or start them together. If only one capture starts after a coordinated request, the orchestrator requests a stop for the capture it just started, displays the error and verifies the stop result. A pre-existing independent capture stays under operator control. Each capture preserves its source files, timestamps and manifest. NHR workflow evidence follows its own lifecycle. |
| Workflow execution | The operator selects an approved profile, reviews preflight and its blockers, confirms the start and monitors the current step. The interface must allow the operator to stop an active workflow or sequence. It displays the stop request, terminal result and final cycler verification separately. When the operator reopens the interface, they can recover the active run. Early completion of the active step is desirable if the interface can reuse the existing NHR-RT command with the same rules and operator audit trail. |
| Session folder and merged CSV | The session record identifies the DUT, cycler, exact profile, result and available files. If the merge option is selected at launch, the merged CSV is generated automatically as soon as the required sources are finalized. The operator can also start the merge after the test. It follows current CAN-PY conventions. The interface shows merge status and errors and provides access to the original files. |
| Profile preview | Before launch, the operator can review the sequence, setpoints, units, termination conditions, thresholds and the curve of a CSV profile. Duplication and graphical editing are part of the proposed v1.0.0 direction. |

## v0.4.0 acceptance criteria

- **Independent operation.** From the same entry point, a CAN-only session and
  an NHR-only session each support live monitoring and retrieval of their
  source files.
- **Combined test.** On one cycler, the operator selects an existing
  workflow, starts CAN capture before preflight, then starts and monitors
  the test. With SoP active, the operator can see the requested setpoint,
  the applied setpoint and the actual measurement.
- **Partial coordinated capture start.** If one source fails to start, the
  interface identifies it, requests a stop for the capture it just started
  and shows its final state. A pre-existing capture and workflow evidence
  follow their own lifecycles.
- **Recovery and stop.** After closing and reopening the interface during
  a run, the operator can recover the same run and request a stop. The
  terminal result and cycler verification status are available for review.
- **Post-processing.** The source files and manifests are accessible from
  the session. The merged CSV is generated automatically when the option
  is enabled and can be generated on demand after a session when the option
  is disabled.

## Proposed v1.0.0 direction

These goals guide the architecture. Review the scope again when v1.0.0
development starts.

| Goal | Direction |
| --- | --- |
| Environment transfer | Move the environment from the development PC to a bench PC and replicate it across multiple workstations. Each bench has its own configuration. A commissioning procedure supports handover to a trained engineer. |
| Workflow authoring and approval | Create or duplicate a sequence in a readable view, review its parameters and run a simulation. The same person can author and approve. Provide a button to compute or verify the SHA-256 digest of the profile and its CSV files. Approval is an explicit action linked to that digest. A content change requires another review. |
| History and traceability | Find tests by DUT, test or campaign, and open logs and source files. A small set of metadata supports quick comparisons. Advanced replay and detailed plot comparisons are candidates for later releases. |
| One-off tests | Prefer a short, bounded workflow that is quick to verify when demonstrating behavior or exploring a limit. If that workflow meets the need, a full manual mode and live setpoint editing remain outside the proposed scope. |

## Repository organization

Version 0.4.0 keeps two repositories and delivers one common entry point.
A specific CAN-PY version and a specific NHR-RT version are tested together.
The orchestrator uses the interfaces of both engines.

A monorepo remains an option if cross-repository testing, updates or
migration to another PC remain difficult. The engines run in separate
processes under either repository structure. Portability is measured by
the ability to reproduce the bench environment with its versions and
configuration.
