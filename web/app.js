const BARS = { SEATS_AVAILABLE: [1, "l1"], STANDING: [2, "l2"], CROWDED: [3, "l3"], FULL: [4, "l4"] };
const STR = {
  id: {
    title: "Lega · Seberapa penuh bus berikutnya",
    banner: "DATA SIMULASI · bukan data Transjakarta asli",
    pick: "Pilih halte kamu",
    pickHint: "Lihat seberapa penuh setiap bus yang akan datang, untuk seluruh bus dan tiap area.",
    locate: "Pakai lokasi saya",
    locating: "Mencari halte terdekat…",
    nearest: "Halte terdekat. Pilih halte kamu:",
    noGeo: "Lokasi tidak tersedia. Pilih halte dari daftar.",
    denied: "Lokasi tidak dibagikan. Pilih halte dari daftar.",
    orChoose: "Atau pilih dari daftar",
    search: "Cari halte…",
    change: "Ganti halte",
    toward: "Arah",
    min: "mnt",
    stopsAway: n => (n === 1 ? "1 halte lagi" : `${n} halte lagi`),
    doors: d => `Platform ${d}`,
    bus: "Bus",
    estimate: "Perkiraan dari tipe bus saja",
    women: "Area wanita",
    mixed: "Area campuran",
    measured: (stop, m) => `Diukur di ${stop}, ${m} mnt lalu`,
    stale: "Data lama",
    noData: "Tidak ada data terbaru",
    full: p => `${p}% terisi`,
    type: { SB: "Bus tunggal", MB: "Bus sedang", AB: "Bus gandeng", MAXI: "Bus maxi", LE: "Bus low entry" },
    ask: "Apakah level ini benar?",
    yes: "Ya",
    no: "Tidak",
    thanks: "Terima kasih atas jawabanmu.",
    sendError: "Gagal mengirim. Coba lagi.",
    empty: "Belum ada bus dengan data di halte ini.",
    reconnect: "Menyambung ulang…",
    stopped: "Pembaruan berhenti. Muat ulang halaman.",
    unknown: "Halte ini tidak ditemukan.",
    announce: (route, dir, bus, women) => `Rute ${route} ${dir}: bus ${bus}${women ? `, area wanita ${women}` : ""}`,
    other: "en",
    langButton: "English",
    langLabel: "Switch to English",
    note: "Kepadatan diukur saat bus meninggalkan halte dan bisa berubah di halte berikutnya.",
    privacy: "Privasi",
    all: "Semua",
    stopTag: "Halte",
    eta: "Perkiraan tiba",
    wholeRoute: "Lihat seluruh rute",
    back: "‹ Kembali",
    tabStops: "Halte",
    tabRoutes: "Rute",
    routeFilter: "Filter rute",
    routeUnknown: "Rute ini tidak ditemukan.",
    nearbyTitle: m => `${m} m dari lokasimu`,
    atStop: s => `di ${s}`,
    betweenStops: "dalam perjalanan",
    levels: { SEATS_AVAILABLE: "Ada kursi", STANDING: "Bisa berdiri", CROWDED: "Padat", FULL: "Penuh" },
  },
  en: {
    title: "Lega · How full is the next bus?",
    banner: "SIMULATED DATA · not real Transjakarta data",
    pick: "Pick your bus stop",
    pickHint: "See how full each upcoming bus is, for the whole bus and each area.",
    locate: "Use my location",
    locating: "Finding bus stops near you…",
    nearest: "Nearest bus stops. Pick yours:",
    noGeo: "Location is not available. Pick your bus stop from the list.",
    denied: "Location was not shared. Pick your bus stop from the list.",
    orChoose: "Or pick from the list",
    search: "Search bus stops…",
    change: "Change bus stop",
    toward: "Toward",
    min: "min",
    stopsAway: n => (n === 1 ? "1 stop away" : `${n} stops away`),
    doors: d => `Platform ${d}`,
    bus: "Bus",
    estimate: "Estimate from the bus type only",
    women: "Women's area",
    mixed: "Mixed area",
    measured: (stop, m) => `Measured at ${stop}, ${m} min ago`,
    stale: "Old data",
    noData: "No recent data",
    full: p => `${p}% full`,
    type: { SB: "Single bus", MB: "Medium bus", AB: "Articulated bus", MAXI: "Maxi bus", LE: "Low-entry bus" },
    ask: "Was this level right?",
    yes: "Yes",
    no: "No",
    thanks: "Thank you for your answer.",
    sendError: "Could not send. Try again.",
    empty: "No bus with a reading at this bus stop yet.",
    reconnect: "Reconnecting…",
    stopped: "Updates stopped. Reload the page to try again.",
    unknown: "This bus stop was not found.",
    announce: (route, dir, bus, women) => `Route ${route} ${dir}: bus ${bus}${women ? `, women's area ${women}` : ""}`,
    other: "id",
    langButton: "Bahasa Indonesia",
    langLabel: "Ganti ke Bahasa Indonesia",
    note: "Load is measured as each bus leaves a bus stop and can change at the next stop.",
    privacy: "Privacy",
    all: "All",
    stopTag: "Bus stop",
    eta: "Estimated arrival",
    wholeRoute: "See the whole route",
    back: "‹ Back",
    tabStops: "Bus stops",
    tabRoutes: "Routes",
    routeFilter: "Route filter",
    routeUnknown: "This route was not found.",
    nearbyTitle: m => `${m} m from you`,
    atStop: s => `at ${s}`,
    betweenStops: "on the way",
    levels: { SEATS_AVAILABLE: "Seats", STANDING: "Standing", CROWDED: "Crowded", FULL: "Full" },
  },
};
// A reading older than 5 min shows as stale, older than 15 min as no recent data (plan 3.10).
const STALE_S = 300;
const NO_DATA_S = 900;

const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
let lang = localStorage.getItem("lega.lang") === "en" ? "en" : "id";
let t = STR[lang];
let board = null;
let doorsOf = {};
let shown = "";
let trips = [];
let selected = params.get("route") || "";
let routeData = null;
let routeBuses = [];
let drawPick = null;
const open = new Set();
const answered = new Map();
const lastLevels = new Map();

const place = direction => direction.replace(/^Toward /, "");

function say(id, key) {
  const el = $(id);
  if (key) el.dataset.t = key;
  else delete el.dataset.t;
  el.textContent = key ? t[key] : "";
}

function applyLang() {
  t = STR[lang];
  document.documentElement.lang = lang;
  document.title = t.title;
  document.querySelectorAll("[data-t]").forEach(el => { el.textContent = t[el.dataset.t]; });
  document.querySelectorAll("[data-t-label]").forEach(el => el.setAttribute("aria-label", t[el.dataset.tLabel]));
  $("halte-select").setAttribute("label", t.orChoose);
  $("halte-select").setAttribute("placeholder", t.search);
  const button = $("lang");
  button.textContent = t.langButton;
  button.lang = t.other;
  button.setAttribute("aria-label", t.langLabel);
  if (board) {
    shown = "";
    render();
  }
  if (trips.length) drawChips();
  if (routeData) drawRoute();
  if (drawPick) drawPick();
}

const esc = text => String(text ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const byRoute = (a, b) => a.localeCompare(b, undefined, { numeric: true });
const lineOf = route => { const n = parseInt(route, 10); return n >= 1 && n <= 14 ? n : 0; };
const glyphState = ago => (ago > NO_DATA_S ? "nodata" : ago > STALE_S ? "stale" : "fresh");

function drawChips() {
  const routes = [...new Set(trips.map(x => x.route))].sort(byRoute);
  const chip = (route, label) =>
    `<button type="button" class="chip" data-line="${lineOf(route)}" data-route="${esc(route)}" aria-pressed="${selected === route}">${esc(label)}</button>`;
  // Replacing the row destroys the focused chip, so focus goes back to the chip for the same route.
  const box = $("chips");
  const focused = box.contains(document.activeElement) ? document.activeElement.dataset.route : null;
  box.innerHTML = chip("", t.all).replace('data-line="0"', 'data-line="all"') + routes.map(r => chip(r, r)).join("");
  if (focused !== null) box.querySelector(`[data-route="${CSS.escape(focused)}"]`)?.focus();
}

function feedback(a) {
  const state = answered.get(a.bus_id);
  if (state === "sent") return `<p class="app-fb" role="status">${t.thanks}</p>`;
  return `<div class="app-fb"><span>${t.ask}</span>
    <button type="button" id="y-${a.bus_id}" data-right="1">${t.yes}</button>
    <button type="button" id="n-${a.bus_id}" data-right="0">${t.no}</button>
    ${state === "error" ? `<span role="status">${t.sendError}</span>` : ""}</div>`;
}

function card(a) {
  const ago = Math.max(1, Math.round(a.measured_ago_s / 60));
  const noData = a.measured_ago_s > NO_DATA_S;
  const stale = a.measured_ago_s > STALE_S;
  const doors = doorsOf[a.stop_id];
  const whole = a.tier === "T2";
  const bus = whole ? a.levels.bus : null;
  const glyph = `<lega-bus-glyph type="${esc(a.bus_type)}" women="${bus ?? a.levels.women}" mixed="${bus ?? a.levels.mixed}" state="${glyphState(a.measured_ago_s)}"></lega-bus-glyph>`;
  const areas = whole ? t.estimate : `${t.women}: ${t.levels[a.levels.women]} · ${t.mixed}: ${t.levels[a.levels.mixed]}`;
  const trip = trips.find(x => x.route === a.route && x.direction === a.direction);
  return `<details class="app-bus${stale ? " stale" : ""}" data-bus="${esc(a.bus_id)}"${open.has(a.bus_id) ? " open" : ""}>
    <summary id="s-${esc(a.bus_id)}">
      <span class="app-bus-top">
        <lega-route-badge route="${esc(a.route)}"></lega-route-badge>
        <span class="lega-plate">${esc(a.bus_id)}</span>
        <span class="app-eta"><span class="sub">${t.eta}</span><span class="mins">${a.eta_min} ${t.min}</span></span>
      </span>
      <span class="app-dest sub">${t.stopsAway(a.stops_away)}${doors ? ` · ${t.doors(doors)}` : ""}</span>
      <span class="app-level">${noData ? `<span class="app-nodata">${t.noData}</span>` : `${glyph}<lega-level level="${a.levels.bus}"></lega-level>`}</span>
      ${noData ? "" : `<span class="app-areas">${areas}</span>`}
      <span class="fresh">${t.measured(esc(a.measured_at_stop), ago)}${stale && !noData ? ` · ${t.stale}` : ""}</span>
    </summary>
    <div class="app-detail">
      ${noData || whole ? "" : `<p>${t.women}: ${t.full(a.load_pct.women)} · ${t.mixed}: ${t.full(a.load_pct.mixed)}</p>`}
      <p>${t.type[a.bus_type] || esc(a.bus_type)}</p>
      ${trip ? `<p><a class="app-link" href="app.html?trip=${encodeURIComponent(trip.trip)}">${t.wholeRoute}</a></p>` : ""}
      ${noData ? "" : feedback(a)}
    </div>
  </details>`;
}

function render() {
  const groups = new Map();
  for (const a of board.arrivals.filter(x => !selected || x.route === selected)) {
    const list = groups.get(a.direction) || [];
    if (list.length < 3 || selected) list.push(a);
    groups.set(a.direction, list);
  }
  const html = groups.size
    ? [...groups].map(([dir, list]) =>
      `<section class="app-dir"><h2>${t.toward} ${place(dir)}</h2>${list.map(card).join("")}</section>`).join("")
    : `<p class="empty">${t.empty}</p>`;
  if (html === shown) return;
  // Rewriting the list would drop keyboard focus, so it goes back to the same control.
  const focused = document.activeElement && document.activeElement.id;
  $("arrivals").innerHTML = shown = html;
  if (focused && $(focused)) $(focused).focus();
}

function announce(arrivals) {
  const changes = [];
  for (const a of arrivals) {
    const now = `${a.levels.bus}/${a.levels.women}`;
    const before = lastLevels.get(a.bus_id);
    if (before !== undefined && before !== now) {
      changes.push(t.announce(a.route, `${t.toward} ${place(a.direction)}`, t.levels[a.levels.bus], a.tier === "T2" ? "" : t.levels[a.levels.women]));
    }
    lastLevels.set(a.bus_id, now);
  }
  if (changes.length) $("announce").textContent = changes.join(". ");
}

async function send(a, right) {
  const res = await fetch("/api/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ vehicle_id: a.bus_id, stop_id: a.stop_id, level: a.levels.bus, right }),
  }).catch(() => null);
  answered.set(a.bus_id, res && res.ok ? "sent" : "error");
  shown = "";
  render();
  if (answered.get(a.bus_id) === "sent") $(`s-${a.bus_id}`).focus();
}

function showBoard(ids) {
  $("board").hidden = false;
  $("arrivals").addEventListener("toggle", ev => {
    const id = ev.target.dataset.bus;
    if (ev.target.open) open.add(id);
    else open.delete(id);
  }, true);
  $("arrivals").addEventListener("click", ev => {
    const button = ev.target.closest("[data-right]");
    if (!button) return;
    const id = button.closest("[data-bus]").dataset.bus;
    const a = board.arrivals.find(x => x.bus_id === id);
    if (a) send(a, button.dataset.right === "1");
  });

  const path = ids.map(encodeURIComponent).join(",");
  fetch(`/api/stops/${path}/trips`).then(r => (r.ok ? r.json() : [])).then(list => { trips = list; drawChips(); shown = ""; if (board) render(); });
  $("chips").addEventListener("click", ev => {
    const chip = ev.target.closest("[data-route]");
    if (!chip) return;
    selected = chip.dataset.route;
    const next = new URL(location.href);
    if (selected) next.searchParams.set("route", selected);
    else next.searchParams.delete("route");
    history.replaceState(null, "", next);
    drawChips();
    shown = "";
    render();
  });
  const es = new EventSource(`/api/stops/${path}/stream?limit=30`);
  es.onmessage = ev => {
    board = JSON.parse(ev.data);
    say("board-status", null);
    $("halte-name").textContent = board.stop.name;
    doorsOf = Object.fromEntries(ids.map((id, i) => [id, board.stop.doors[i]]));
    render();
    announce(board.arrivals);
  };
  // The browser retries a dropped connection by itself, but gives up for good on an error response.
  es.onerror = async () => {
    if (es.readyState !== EventSource.CLOSED) { say("board-status", "reconnect"); return; }
    const res = await fetch(`/api/stops/${path}/arrivals`);
    say("board-status", res.ok ? "stopped" : "unknown");
  };
}

function distanceM(lat1, lon1, lat2, lon2) {
  const rad = Math.PI / 180, x = (lon2 - lon1) * rad * Math.cos((lat1 + lat2) / 2 * rad), y = (lat2 - lat1) * rad;
  return Math.round(Math.hypot(x, y) * 6371000);
}

const go = busStop => { location.href = `app.html?stop=${busStop.ids.map(encodeURIComponent).join(",")}`; };

function drawRoute() {
  const buses = routeBuses;
  const busItem = b => `<span class="rv-bus"><lega-bus-glyph type="${esc(b.bus_type)}" women="${b.tier === "T2" ? b.levels?.bus ?? "" : b.levels?.women ?? ""}" mixed="${b.tier === "T2" ? b.levels?.bus ?? "" : b.levels?.mixed ?? ""}" state="${b.levels ? glyphState(b.measured_ago_s) : "nodata"}"></lega-bus-glyph>${b.levels ? `<lega-level level="${b.levels.bus}"></lega-level>` : `<span class="app-nodata">${t.noData}</span>`}<span class="lega-plate">${esc(b.bus_id)}</span></span>`;
  $("route-line").innerHTML = routeData.stops.map((stop, i) => {
    const at = buses.filter(b => b.position === i).map(busItem).join("");
    const between = buses.filter(b => b.position === i + 0.5).map(busItem).join("");
    return `<li class="rv-stop"><span class="rv-name">${esc(stop.name)}</span>${at}</li>${between ? `<li class="rv-gap"><span class="sub">${t.betweenStops}</span>${between}</li>` : ""}`;
  }).join("");
}

async function showRoute(trip) {
  $("route").hidden = false;
  const routes = await (await fetch("/api/routes")).json();
  routeData = routes.find(r => r.trip === trip);
  if (!routeData) { say("route-status", "routeUnknown"); return; }
  $("route-badge").setAttribute("route", routeData.route);
  $("route-title").textContent = routeData.name;
  $("route-dir").textContent = `${t.toward} ${place(routeData.direction)}`;
  const es = new EventSource(`/api/routes/${encodeURIComponent(trip)}/stream`);
  es.onmessage = ev => { routeBuses = JSON.parse(ev.data).buses; say("route-status", null); drawRoute(); };
  es.onerror = () => { if (es.readyState !== EventSource.CLOSED) say("route-status", "reconnect"); };
}

async function showPick() {
  $("pick").hidden = false;
  const stops = await (await fetch("/api/stops")).json();
  // One bus stop has a platform per door group. Passengers pick the bus stop by its name.
  const byName = new Map();
  for (const s of stops) {
    const h = byName.get(s.name) || { name: s.name, ids: [], lats: [], lons: [], routes: new Set() };
    h.ids.push(s.id);
    h.lats.push(s.lat);
    h.lons.push(s.lon);
    s.routes.forEach(r => h.routes.add(r));
    byName.set(s.name, h);
  }
  const mean = xs => xs.reduce((sum, x) => sum + x, 0) / xs.length;
  const busStops = [...byName.values()]
    .map(h => ({ name: h.name, ids: h.ids, lat: mean(h.lats), lon: mean(h.lons), routes: [...h.routes].sort() }))
    .sort((a, b) => a.name.localeCompare(b.name, "id"));
  // The page script runs before the module that defines the picker, so wait for it.
  await customElements.whenDefined("lega-picker");
  const picker = $("halte-select");
  picker.items = busStops.map((h, i) => ({ value: String(i), label: `${h.name} · ${h.routes.join(", ")}` }));
  picker.addEventListener("pick", ev => go(busStops[ev.detail]));

  // Before the passenger shares a location, the bus stops with the most routes are the likeliest picks.
  // The notes are functions so a language switch redraws them in the new language.
  let cards = [...busStops].sort((a, b) => b.routes.length - a.routes.length).slice(0, 8)
    .map(h => ({ h, note: () => h.routes.join(" · ") }));
  let routes = [];
  drawPick = () => {
    $("nearby").innerHTML = cards.map(({ h, note }) =>
      `<button type="button" class="app-card"><span class="app-tag">${t.stopTag}</span><b>${esc(h.name)}</b><span class="sub">${esc(note())}</span></button>`).join("");
    $("nearby").querySelectorAll("button").forEach((b, i) => { b.onclick = () => go(cards[i].h); });
    $("routes").innerHTML = routes.map(r =>
      `<a class="app-card app-route-card" href="app.html?trip=${encodeURIComponent(r.trip)}"><lega-route-badge route="${esc(r.route)}"></lega-route-badge><span><b>${esc(r.name)}</b><span class="sub">${t.toward} ${esc(place(r.direction))}</span></span></a>`).join("");
  };
  drawPick();
  routes = (await (await fetch("/api/routes")).json())
    .sort((a, b) => byRoute(a.route, b.route) || a.trip.localeCompare(b.trip));
  drawPick();
  for (const [tab, other, list, otherList] of [["tab-stops", "tab-routes", "nearby", "routes"], ["tab-routes", "tab-stops", "routes", "nearby"]]) {
    $(tab).onclick = () => {
      $(tab).setAttribute("aria-pressed", "true");
      $(other).setAttribute("aria-pressed", "false");
      $(list).hidden = false;
      $(otherList).hidden = true;
    };
  }

  $("locate").onclick = () => {
    if (!navigator.geolocation) { say("locate-status", "noGeo"); return; }
    say("locate-status", "locating");
    navigator.geolocation.getCurrentPosition(pos => {
      const { latitude: lat, longitude: lon } = pos.coords;
      const near = busStops.map(h => ({ h, m: distanceM(lat, lon, h.lat, h.lon) }))
        .sort((a, b) => a.m - b.m).slice(0, 5);
      say("locate-status", "nearest");
      cards = near.map(({ h, m }) => ({ h, note: () => t.nearbyTitle(m) }));
      drawPick();
    }, () => say("locate-status", "denied"));
  };
}

$("lang").onclick = () => {
  lang = t.other;
  localStorage.setItem("lega.lang", lang);
  applyLang();
};
applyLang();
const stopParam = params.get("stop");
const tripParam = params.get("trip");
if (stopParam) showBoard(stopParam.split(",").filter(Boolean));
else if (tripParam) showRoute(tripParam);
else showPick();
