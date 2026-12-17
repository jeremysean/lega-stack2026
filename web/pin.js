// The passenger view dims a reading after 5 min and shows no data after 15 min.
const STALE_S = 300;
const NO_DATA_S = 900;
const readingState = seconds => (seconds > NO_DATA_S ? "nodata" : seconds > STALE_S ? "stale" : "fresh");
const PINS_KEY = "lega.pins";
const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const pins = JSON.parse(localStorage.getItem(PINS_KEY) || "[]");
const savePins = () => localStorage.setItem(PINS_KEY, JSON.stringify(pins));
const pinUrl = p => `pin.html?stop=${encodeURIComponent(p.stop)}&trip=${encodeURIComponent(p.trip)}`;
const platform = s => s.doors ? `${s.name} · doors ${s.doors}` : s.name;

async function showPinned(stop, trip) {
  $("pinned").hidden = false;
  const tripsUrl = `/api/stops/${encodeURIComponent(stop)}/trips`;
  const stale = "This route no longer stops here. Remove this pin or pin another route.";
  let pin = pins.find(p => p.stop === stop && p.trip === trip);
  $("unpin").hidden = !pin;
  if (!pin) {
    const [board, trips] = await Promise.all([`/api/stops/${encodeURIComponent(stop)}/arrivals`, tripsUrl]
      .map(async url => { const res = await fetch(url); return res.ok ? res.json() : null; }));
    const t = trips && trips.find(t => t.trip === trip);
    if (!t) { $("pin-status").textContent = stale; return; }
    pin = { stop, trip, route: t.route, direction: t.direction, platform: platform({ name: board.stop.name, doors: board.stop.doors[0] }) };
  }
  $("pin-route").setAttribute("route", pin.route);
  $("pin-direction").textContent = pin.direction;
  $("pin-stop").textContent = pin.platform;
  $("other-pins").innerHTML = pins.filter(p => p !== pin).map(p =>
    `<a href="${pinUrl(p)}">${p.route} · ${p.direction} at ${p.platform}</a>`).join("");
  $("unpin").onclick = () => {
    pins.splice(pins.indexOf(pin), 1);
    savePins();
    location.replace(pins.length ? pinUrl(pins[0]) : "pin.html?new=1");
  };

  const es = new EventSource(`/api/stops/${encodeURIComponent(stop)}/stream?trip=${encodeURIComponent(trip)}&limit=3`);
  let shown = "";
  es.onmessage = ev => {
    const board = JSON.parse(ev.data);
    $("pin-status").textContent = "";
    // The stream repeats every 2 s. Rewrite only on change so screen readers announce real updates.
    const key = board.arrivals.map(a => [a.bus_id, a.eta_min, a.stops_away, a.tier, a.bus_type, a.levels.bus, a.levels.women,
      a.levels.mixed, a.measured_at_stop, readingState(a.measured_ago_s)].join("|")).join("\n");
    if (key === shown) return;
    shown = key;
    if (!board.arrivals.length) {
      $("buses").innerHTML = `<p class="empty">No bus on this route with a reading yet.</p>`;
      return;
    }
    const list = document.createElement("div");
    list.className = "sd-list";
    for (const a of board.arrivals) {
      const item = document.createElement("section");
      item.className = "sd-item";
      const card = document.createElement("lega-bus-card");
      card.arrival = a;
      item.append(card);
      list.append(item);
    }
    $("buses").replaceChildren(list);
  };
  // The browser retries a dropped connection by itself, but gives up for good on an error
  // response, such as the 404 for a pin whose route no longer stops here.
  es.onerror = async () => {
    if (es.readyState !== EventSource.CLOSED) { $("pin-status").textContent = "Reconnecting…"; return; }
    const res = await fetch(tripsUrl);
    const served = res.ok && (await res.json()).some(t => t.trip === trip);
    $("buses").innerHTML = shown = "";
    $("pin-status").textContent = served ? "Updates stopped. Reload the page to try again." : stale;
  };
}

function distanceM(lat1, lon1, lat2, lon2) {
  const rad = Math.PI / 180, x = (lon2 - lon1) * rad * Math.cos((lat1 + lat2) / 2 * rad), y = (lat2 - lat1) * rad;
  return Math.round(Math.hypot(x, y) * 6371000);
}

async function chooseStop(stop) {
  const trips = await (await fetch(`/api/stops/${encodeURIComponent(stop.id)}/trips`)).json();
  $("trips").hidden = false;
  $("trips-stop").textContent = platform(stop);
  $("trip-list").innerHTML = trips.length
    ? trips.map((t, i) => `<button type="button" class="app-card app-route-card pin-trip" data-i="${i}">
        <lega-route-badge route="${t.route}"></lega-route-badge><span><b>Pin ${t.direction}</b></span></button>`).join("")
    : `<p class="empty">No route boards here.</p>`;
  $("trip-list").querySelectorAll("button").forEach(b => b.onclick = () => {
    const t = trips[b.dataset.i];
    const pin = { stop: stop.id, trip: t.trip, route: t.route, direction: t.direction, platform: platform(stop) };
    const old = pins.findIndex(p => p.stop === pin.stop && p.trip === pin.trip);
    if (old >= 0) pins.splice(old, 1);
    pins.unshift(pin);
    savePins();
    location.href = pinUrl(pin);
  });
  $("trips").scrollIntoView();
}

async function showSetup() {
  $("setup").hidden = false;
  const stops = await (await fetch("/api/stops")).json();
  // The page script runs before the module that defines the picker, so wait for it.
  await customElements.whenDefined("lega-picker");
  const picker = $("stop-select");
  picker.items = stops.map((s, i) => ({ value: String(i), label: `${platform(s)} · ${s.routes.join(", ")}` }));
  picker.addEventListener("pick", ev => chooseStop(stops[ev.detail]));

  $("locate").onclick = () => {
    if (!navigator.geolocation) { $("locate-status").textContent = "Location is not available. Choose your bus stop below."; return; }
    $("locate-status").textContent = "Finding bus stops near you…";
    navigator.geolocation.getCurrentPosition(pos => {
      const { latitude: lat, longitude: lon } = pos.coords;
      const near = stops.map(s => ({ s, m: distanceM(lat, lon, s.lat, s.lon) }))
        .sort((a, b) => a.m - b.m).slice(0, 5);
      // GPS error at a long bus stop is often 10 to 30 m, so the passenger confirms the platform.
      $("locate-status").textContent = "Nearest bus stops. Confirm yours:";
      $("nearby").innerHTML = near.map(({ s, m }, i) =>
        `<button type="button" class="app-card pin-stop" data-i="${i}"><b>${platform(s)}</b><span class="sub">${m} m</span></button>`).join("");
      $("nearby").querySelectorAll("button").forEach(b => b.onclick = () => chooseStop(near[b.dataset.i].s));
    }, () => { $("locate-status").textContent = "Location was not shared. Choose your bus stop below."; });
  };
}

let installPrompt;
addEventListener("beforeinstallprompt", ev => {
  ev.preventDefault();
  installPrompt = ev;
  $("install").hidden = false;
  $("install-hint").hidden = true;
});
$("install").onclick = () => installPrompt && installPrompt.prompt();

const stop = params.get("stop"), trip = params.get("trip");
if (stop && trip) showPinned(stop, trip);
else if (pins.length && !params.has("new")) location.replace(pinUrl(pins[0]));
else showSetup();
