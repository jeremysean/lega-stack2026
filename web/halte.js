import "./components/sim-banner.js";
import "./components/arrival-row.js";
import { rowKey } from "./components/format.js";

// One screen covers one or more platforms (door groups): ?stop=G00117 or ?stop=G00117,G00120.
const SHOWN = 3;
const MSG = {
  empty: "Belum ada bus dengan data di halte ini.",
  reconnecting: "Menyambung ulang…",
  stopped: "Pembaruan berhenti. Muat ulang halaman.",
  unknown: "Halte ini tidak ditemukan.",
};

const $ = id => document.getElementById(id);
const stopParam = new URLSearchParams(location.search).get("stop") || "G00034";
const ids = stopParam.split(",").filter(Boolean);
const path = ids.map(encodeURIComponent).join(",");

const option = (value, label, selected) => {
  const o = document.createElement("option");
  o.value = value;
  o.textContent = label;
  o.selected = selected;
  return o;
};

async function fillPicker() {
  const stops = await (await fetch("/api/stops")).json();
  const select = $("stop-select");
  const label = s => `${s.name} · ${s.doors || "-"} · ${s.routes.join(", ")}`;
  if (ids.length > 1) {
    // A screen over several platforms has no single entry in the list, so it gets its own.
    const first = stops.find(s => s.id === ids[0]);
    select.append(option(stopParam, `${first ? first.name : stopParam} · ${ids.length}`, true));
  }
  select.append(...stops.map(s => option(s.id, label(s), ids.length === 1 && s.id === ids[0])));
  select.onchange = () => { location.search = `?stop=${select.value}`; };
}

let shown = "";
function render(board) {
  $("stall").hidden = board.sim_ok !== false;
  $("stop-name").textContent = board.stop.name;
  const doors = board.stop.doors.filter(Boolean);
  $("doors").textContent = doors.length ? `Pintu ${doors.join(" · ")}` : "";
  $("status").textContent = "";

  const arrivals = board.arrivals.slice(0, SHOWN).map(a => ({
    ...a,
    doors: ids.length > 1 ? board.stop.doors[ids.indexOf(a.stop_id)] : "",
  }));
  const key = arrivals.map(rowKey).join("\n");
  if (key === shown) return;
  shown = key;
  if (!arrivals.length) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = MSG.empty;
    $("rows").replaceChildren(empty);
    return;
  }
  $("rows").replaceChildren(...arrivals.map(a => {
    const row = document.createElement("lega-arrival-row");
    row.arrival = a;
    return row;
  }));
}

function connect() {
  const events = new EventSource(`/api/stops/${path}/stream?limit=${SHOWN}`);
  events.onmessage = ev => render(JSON.parse(ev.data));
  // The browser retries a dropped connection, but gives up for good on an error response.
  events.onerror = async () => {
    if (events.readyState !== EventSource.CLOSED) { $("status").textContent = MSG.reconnecting; return; }
    const res = await fetch(`/api/stops/${path}/arrivals`);
    $("status").textContent = res.ok ? MSG.stopped : MSG.unknown;
  };
}

const tick = () => {
  $("clock").textContent = new Date().toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" });
};
setInterval(tick, 1000);
tick();
fillPicker();
connect();
