import "./components/picker.js";
import "./components/sim-banner.js";
import "./components/arrival-row.js";
import "./components/route-badge.js";
import { formatClock, rowKey } from "./components/format.js";

// One screen covers one or more platforms (door groups): ?stop=G00117 or ?stop=G00117,G00120.
// A physical display listed in data/screens.json opens by name: ?screen=senen-monas.
const SHOWN = 5;
const MSG = {
  empty: "Belum ada bus dengan data di halte ini.",
  reconnecting: "Menyambung ulang…",
  stopped: "Pembaruan berhenti. Muat ulang halaman.",
  unknown: "Halte ini tidak ditemukan.",
};

const $ = id => document.getElementById(id);
const query = new URLSearchParams(location.search);
const screens = await (await fetch("/api/screens")).json();
const screen = screens.find(s => s.id === query.get("screen"));
const stopParam = screen ? screen.stops.join(",") : query.get("stop") || "G00034";
const screenValue = id => `screen:${id}`;
const ids = stopParam.split(",").filter(Boolean);
const path = ids.map(encodeURIComponent).join(",");

// Route numbers sort as numbers first, so 2 comes before 10 and 2A after 2.
const byRoute = (a, b) => a.localeCompare(b, undefined, { numeric: true });

function showRoutes(routes) {
  const badges = routes.sort(byRoute).map(route => {
    const badge = document.createElement("lega-route-badge");
    badge.setAttribute("route", route);
    return badge;
  });
  $("routes").replaceChildren(...badges);
}

async function fillPicker() {
  const stops = await (await fetch("/api/stops")).json();
  const items = stops.map(s => ({ value: s.id, label: `${s.name} · ${s.doors || "-"} · ${s.routes.join(", ")}` }));
  items.unshift(...screens.map(s => ({ value: screenValue(s.id), label: `${s.name} · ${s.stops.length}` })));
  if (ids.length > 1 && !screen) {
    // A hand listed set of platforms has no entry in the list, so it gets its own.
    const first = stops.find(s => s.id === ids[0]);
    items.unshift({ value: stopParam, label: `${first ? first.name : stopParam} · ${ids.length}` });
  }
  showRoutes([...new Set(stops.filter(s => ids.includes(s.id)).flatMap(s => s.routes))]);
  const picker = $("stop-select");
  picker.items = items;
  picker.value = screen ? screenValue(screen.id) : stopParam;
  picker.addEventListener("pick", ev => {
    const named = ev.detail.startsWith("screen:");
    location.search = named ? `?screen=${ev.detail.slice(7)}` : `?stop=${ev.detail}`;
  });
}

let shown = "";
function render(board) {
  $("stall").hidden = board.sim_ok !== false;
  $("stop-name").textContent = board.stop.name;
  const doors = board.stop.doors.filter(Boolean);
  $("doors").textContent = doors.length ? `Platform ${doors.join(" · ")}` : "";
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

const tick = () => { $("clock").textContent = formatClock(); };
setInterval(tick, 1000);
tick();
fillPicker();
connect();
