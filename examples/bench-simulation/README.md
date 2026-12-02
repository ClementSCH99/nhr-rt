# Bench access on Windows

The example uses two simulated cyclers and a virtual CAN bus. The CAN worker
decodes the fixture DBC using CAN-PY. Neither source requires an adapter.

## Start the launcher

Install the current NHR-RT checkout into the 64-bit app environment, the
32-bit service environment and the separate 64-bit CAN-PY environment. From
the NHR-RT repository root, with the environments already created:

~~~powershell
.\.venv64\Scripts\python.exe -m pip install -e .
.\.venv32\Scripts\python.exe -m pip install -e ".[service]"
..\can-py-dev\.venv-dev\Scripts\python.exe -m pip install -e .
.\.venv64\Scripts\python.exe -m nhr9300.bench --config examples/bench-simulation/bench.json
~~~

The CAN environment needs CAN-PY and its dependencies. The Phase 3 baseline is
CAN-PY revision e49c6e19679547815d27296975fca104dabbd3c0. Adjust the command paths
if your checkouts or environments are arranged differently. The installed
package also provides the nhr9300-bench and nhr9300-can-feed commands.

The launcher opens http://127.0.0.1:9410. Use --no-browser to print the URL
without opening it. Choose a mode and start the required sources or attach
to compatible sources that are already listening.

| Mode | Operator steps |
| --- | --- |
| CAN only | Start the CAN worker with the NHR service stopped. Open a session and check PackVoltage and PackCurrent. |
| NHR only | Start the NHR service with the CAN worker stopped. Check both cycler IDs and acquisition rates. Select sim-1 or sim-2, open a session, and connect the selected cycler. Check voltage, current, power and effective capabilities. |
| CAN + NHR | Start both sources, select a cycler, open a session and connect it. Check both panels. Stop one simulator process and confirm that its source status changes while the other source remains observable. |

Reloading the page or restarting the launcher recovers the open session and
cycler. Close the session before changing mode or cycler. The existing NHR
service owns and retains the connection and acquisition after the UI session
closes. The M1 CAN feed publishes the latest decoded values in memory.

## Understand the bench controls and files

The launcher serves the browser interface, checks which engines are
available, and writes the operator session record. The CAN worker receives
frames and decodes their signals. The NHR service owns the cycler connection,
acquisition and surveillance CSV.

- **Start CAN worker** and **Start NHR service** start the configured
  processes. These buttons appear for stopped sources with a launch command.
- **Open session** saves the selected mode, cycler, engine identities, DUT
  and test context. DUT and test context are operator-entered labels for
  identifying the setup and the reason for the observation.
- **Connect selected cycler** asks the NHR service to initialize that cycler
  and start its surveillance acquisition. If the reply is delayed, the
  launcher checks for the selected cycler's connection and active acquisition
  when it next reads service state.
- **Close session** marks the operator record closed. The engines continue
  running until shut down separately.

Each operator record is stored in
`sessions_root/<session-id>/operator-session.json`. The NHR service writes
its surveillance CSV under its own `output_dir/surveillance/<cycler-id>/`.
That CSV can span several operator sessions when the service stays
connected. The M1 CAN feed keeps its latest values in memory.

## Configure another instance

Both engine URLs must be explicit loopback HTTP endpoints. The first element
of each command is the executable path, relative to the bench configuration
or absolute. Commands run with the bench configuration directory as their
working directory. Omit a command for an attach-only source. The build pin is
optional. To also pin the engine configuration, set expected_config_sha256
to the fingerprint in the engine handshake.

Session records and engine launch logs are under sessions_root. Use a local
writable directory for records. The launcher starts independent processes and
leaves them running when it exits. For simulations where you want to stop an
engine from its console, run it separately using its configured arguments and
working directory, then attach through the same launcher. Close an NHR
service using its existing controlled shutdown procedure.

For CAN adapter access, use nhr9300-can-feed --profile pointing to a CAN-PY
monitoring profile. The M1 feed accepts a DBC and reuses CAN-PY's adapter
selection. BMS forwarding and capture controls are outside this bench-access
view.
