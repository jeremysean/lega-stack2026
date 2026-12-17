import "./components/picker.js";
import "./components/sim-banner.js";
import "./components/arrival-row.js";
import "./components/far-row.js";
import "./components/route-badge.js";
import { formatClock, rowKey } from "./components/format.js";

// One screen covers one or more platforms (door groups): ?stop=G00117 or ?stop=G00117,G00120.
// ?far=1 is the screen for reading from about 6 m (plan 8.3): three buses at a time, the level in large blocks.
// With more buses it shows them in pages of three, one page every 8 s.
const FAR = new URLSearchParams(location.search).has("far");
const PAGE = FAR ? 3 : 5;
const SHOWN = FAR ? 9 : 5;
const PAGE_S = 8;
if (FAR) document.body.classList.add("far");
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
  if (ids.length > 1) {
    // A screen over several platforms has no single entry in the list, so it gets its own.
    const first = stops.find(s => s.id === ids[0]);
    items.unshift({ value: stopParam, label: `${first ? first.name : stopParam} · ${ids.length}` });
  }
  showRoutes([...new Set(stops.filter(s => ids.includes(s.id)).flatMap(s => s.routes))]);
  const picker = $("stop-select");
  picker.items = items;
  picker.value = stopParam;
  picker.addEventListener("pick", ev => { location.search = `?stop=${ev.detail}`; });
}

let shown = "";
let latest = null;
let page = 0;
function render(board) {
  latest = board;
  $("stall").hidden = board.sim_ok !== false;
  $("stop-name").textContent = board.stop.name;
  const doors = board.stop.doors.filter(Boolean);
  $("doors").textContent = doors.length ? `Platform ${doors.join(" · ")}` : "";
  $("status").textContent = "";

  const pages = Math.max(1, Math.ceil(Math.min(board.arrivals.length, SHOWN) / PAGE));
  page %= pages;
  const first = page * PAGE;
  const arrivals = board.arrivals.slice(0, SHOWN).slice(first, first + PAGE).map(a => ({
    ...a,
    doors: ids.length > 1 ? board.stop.doors[ids.indexOf(a.stop_id)] : "",
  }));
  const key = `${page}/${pages}\n${arrivals.map(rowKey).join("\n")}`;
  if (key === shown) return;
  shown = key;
  if (!arrivals.length) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = MSG.empty;
    $("rows").replaceChildren(empty);
    $("pages").replaceChildren();
    return;
  }
  $("rows").replaceChildren(...arrivals.map(a => {
    const row = document.createElement(FAR ? "lega-far-row" : "lega-arrival-row");
    row.arrival = a;
    return row;
  }));
  if (FAR) $("pages").replaceChildren(...Array.from({ length: pages }, (_, n) => Object.assign(document.createElement("span"), { className: n === page ? "on" : "" })));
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

if (FAR) setInterval(() => { if (latest) { page += 1; render(latest); } }, PAGE_S * 1000);

const tick = () => { $("clock").textContent = formatClock(); };
setInterval(tick, 1000);
tick();
fillPicker();
connect();
