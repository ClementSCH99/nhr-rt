"use strict";

const byId = (id) => document.getElementById(id);
const mode = byId("mode");
const cycler = byId("cycler");
const modeNames = { can: "CAN only", nhr: "NHR only", combined: "CAN + NHR" };
const stateNames = {
  ready: "Available", offline: "Stopped", starting: "Starting",
  incompatible: "Incompatible", unreachable: "Connection error", limited: "Capability unavailable",
};
let live = null;
let busy = false;
let connecting = false;
let refreshVersion = 0;
let inventoryIds = "";

function text(id, value) {
  byId(id).textContent = value;
}

function quantity(value, unit) {
  return Number.isFinite(value) ? value.toFixed(2) + " " + unit : "—";
}

function availability(flag) {
  return flag === true ? "Available" : "Unavailable";
}

function facts(id, entries) {
  const nodes = entries.flatMap(([key, value]) => {
    const term = document.createElement("dt");
    const detail = document.createElement("dd");
    term.textContent = key;
    detail.textContent = value;
    return [term, detail];
  });
  byId(id).replaceChildren(...nodes);
}

function render() {
  const { session, sources } = live;
  const selectedMode = session?.mode || mode.value;
  const usesNhr = selectedMode !== "can";
  const usesCan = selectedMode !== "nhr";
  for (const name of ["can", "nhr"]) {
    const source = sources[name];
    const usesSource = name === "can" ? usesCan : usesNhr;
    const detail = source.details;
    const state = byId(name + "-state");
    state.dataset.state = source.state;
    state.textContent = stateNames[source.state] || source.state;
    const description = [source.url];
    if (detail?.build) description.push("v" + detail.build);
    if (detail?.mode) description.push(detail.mode);
    text(name + "-details", description.join(" · "));
    text(name + "-message", source.error ||
      (name === "can" && detail && !detail.capabilities?.includes("decoded_signals")
        ? "DBC decoding unavailable" : ""));
    const launch = byId(name + "-launch");
    launch.hidden = !usesSource || !source.launch_configured || source.state !== "offline";
    launch.disabled = busy;
  }

  mode.disabled = Boolean(session) || busy;
  if (session) mode.value = session.mode;
  const inventory = sources.nhr.inventory || {};
  const ids = Object.keys(inventory);
  if (session?.instrument_id && !ids.includes(session.instrument_id)) ids.push(session.instrument_id);
  const signature = JSON.stringify(ids);
  if (signature !== inventoryIds) {
    const previous = cycler.value;
    const placeholder = new Option("Select a cycler", "");
    placeholder.disabled = true;
    cycler.replaceChildren(placeholder, ...ids.map((id) => new Option(id, id)));
    cycler.value = ids.includes(previous) ? previous : "";
    inventoryIds = signature;
  }
  if (session?.instrument_id) cycler.value = session.instrument_id;
  const id = session?.instrument_id || cycler.value;
  const selected = usesNhr ? inventory[id] : null;
  byId("cycler-field").hidden = !usesNhr;
  cycler.disabled = Boolean(session) || busy || !ids.length;
  for (const field of ["dut", "context"]) {
    byId(field).disabled = Boolean(session) || busy;
    if (session) byId(field).value = session[field];
  }
  text("session-status", session
    ? modeNames[session.mode] + (session.instrument_id ? " · " + session.instrument_id : "") + " · Session open"
    : "No open session");
  byId("open").hidden = Boolean(session);
  byId("open").disabled = busy || (usesNhr && (sources.nhr.state !== "ready" || !selected))
    || (usesCan && sources.can.state !== "ready");
  byId("active-actions").hidden = !session;
  byId("close").disabled = busy;
  byId("connect").hidden = !usesNhr;
  text("connect", connecting ? "Connecting…" : "Connect selected cycler");
  byId("connect").disabled = busy || sources.nhr.state !== "ready" ||
    !selected || Boolean(sources.nhr.snapshot?.instrument?.connected);

  byId("nhr-panel").hidden = !usesNhr;
  const snapshot = sources.nhr.snapshot;
  const connected = snapshot?.instrument?.connected ?? selected?.connected;
  text("cycler-summary", id
    ? id + " · " + (selected ? (connected ? "Connected" : "Disconnected") : "Unavailable")
    : "Select a cycler to inspect its configuration.");
  facts("cycler-config", selected ? [
    ["Backend", selected.backend],
    ["Acquisition rate", selected.requested_rate_hz + " Hz"],
    ["Registered workflow control", availability(selected.remote_workflow_control)],
    ["Primitive compatibility control", availability(selected.primitive_compatibility_control)],
  ] : []);
  const measurement = snapshot?.measurement;
  const value = measurement?.fresh ? measurement.value : null;
  text("voltage", quantity(value?.voltage_v, "V"));
  text("current", quantity(value?.current_a, "A"));
  text("power", quantity(value?.power_w, "W"));
  const requestState = session?.connection_request?.state;
  const noMeasurement = ["pending", "unconfirmed"].includes(requestState)
    ? "Waiting for the service to confirm the cycler connection" : "No current measurement";
  text("measurement", snapshot?.acquisition?.last_error || snapshot?.instrument?.startup_diagnostic?.last_error ||
    (value ? "Measured " + new Date(value.timestamp_utc).toLocaleTimeString()
      : measurement?.available ? "Measurement is stale" : noMeasurement));
  const caps = snapshot?.capabilities;
  facts("capabilities", caps ? [
    ["Voltage range", quantity(caps.voltage_min, "V") + " to " + quantity(caps.voltage_max, "V")],
    ["Maximum charge current", quantity(caps.charge_current_max, "A")],
    ["Maximum discharge current", quantity(caps.discharge_current_max, "A")],
    ["Maximum charge power", quantity(caps.charge_power_max, "W")],
    ["Maximum discharge power", quantity(caps.discharge_power_max, "W")],
  ] : [["Cycler limits", "Unavailable"]]);

  byId("can-panel").hidden = !usesCan;
  const feed = sources.can.snapshot;
  text("can-feed-status", sources.can.error || feed?.error || (feed?.last_frame_utc
    ? feed.frame_count + " frames · Last frame " + new Date(feed.last_frame_utc).toLocaleTimeString()
    : (session ? "Waiting for CAN frames" : "Open a session to view CAN signals.")));
  const signals = (feed?.signals || []).map((item) => {
    const row = document.createElement("tr");
    const values = [item.name, "0x" + item.can_id.toString(16).toUpperCase(),
      Number.isFinite(item.value) ? Number(item.value.toFixed(3)) : item.value, item.unit || "—"];
    for (const value of values) row.insertCell().textContent = value;
    return row;
  });
  byId("signals").replaceChildren(...signals);
}

function error(message) {
  text("action-error", message);
  byId("action-error").hidden = !message;
}

async function refresh() {
  const version = ++refreshVersion;
  try {
    const response = await fetch("/api/status", { cache: "no-store" });
    if (!response.ok) throw new Error("Cannot read bench status.");
    const next = await response.json();
    if (version === refreshVersion) {
      live = next;
      render();
    }
  } catch (failure) {
    if (version === refreshVersion) {
      live = null;
      text("session-status", failure.message);
      for (const id of ["open", "close", "connect", "can-launch", "nhr-launch"]) byId(id).disabled = true;
      for (const id of ["voltage", "current", "power"]) text(id, "—");
      byId("signals").replaceChildren();
    }
  }
}

async function action(path, body) {
  if (busy || !live) return;
  busy = true;
  connecting = path === "/api/session/connect";
  ++refreshVersion;
  error("");
  render();
  try {
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
  } catch (failure) {
    error(failure.message);
  } finally {
    busy = false;
    connecting = false;
    await refresh();
  }
}

byId("setup").addEventListener("submit", (event) => {
  event.preventDefault();
  action("/api/session", {
    mode: mode.value,
    instrument_id: mode.value === "can" ? null : cycler.value,
    dut: byId("dut").value,
    context: byId("context").value,
  });
});
for (const field of [mode, cycler]) field.addEventListener("change", () => { if (live) render(); });
for (const name of ["can", "nhr"]) {
  byId(name + "-launch").addEventListener("click", () => action("/api/launch", { source: name }));
}
for (const name of ["connect", "close"]) {
  byId(name).addEventListener("click", () => action("/api/session/" + name, {
    session_id: live?.session?.session_id,
  }));
}

async function poll() {
  if (!busy) await refresh();
  setTimeout(poll, 1000);
}
poll();
