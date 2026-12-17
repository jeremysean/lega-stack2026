import { el } from "./components/dom.js";
import { boardKey } from "./components/format.js";

const PINS_KEY = "lega.pins";
const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const pins = JSON.parse(localStorage.getItem(PINS_KEY) || "[]");
const savePins = () => localStorage.setItem(PINS_KEY, JSON.stringify(pins));
const pinUrl = p => `pin.html?stop=${encodeURIComponent(p.stop)}&trip=${encodeURIComponent(p.trip)}`;
const platform = s => s.doors ? `${s.name} · Platform ${s.doors}` : s.name;

// The button shows only where the browser can receive a push and the server has push turned on.
async function offerPush(stop, trip) {
  if (!("serviceWorker" in navigator && "PushManager" in window)) return;
  const res = await fetch("/api/push/key");
  if (!res.ok) return;
  const { key } = await res.json();
  const say = text => { $("notify-status").textContent = text; };
  $("notify").hidden = false;
  $("notify").onclick = async () => {
    try {
      if (await Notification.requestPermission() !== "granted") { say("Notifications are blocked for this site."); return; }
      await navigator.serviceWorker.register("sw.js");
      const worker = await navigator.serviceWorker.ready;
      const subscription = await worker.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
      const sent = await fetch("/api/push/subscribe", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ subscription: subscription.toJSON(), stop_id: stop, trip_id: trip }),
      });
      say(sent.ok ? "We will notify you once, for the next bus." : "Could not set the notification. Try again.");
    } catch {
      say("This browser could not set up notifications.");
    }
  };
}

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
  $("other-pins").replaceChildren(...pins.filter(p => p !== pin).map(p => {
    const link = el("a", "", `${p.route} · ${p.direction} at ${p.platform}`);
    link.href = pinUrl(p);
    return link;
  }));
  $("unpin").onclick = () => {
    pins.splice(pins.indexOf(pin), 1);
    savePins();
    location.replace(pins.length ? pinUrl(pins[0]) : "pin.html?new=1");
  };

  offerPush(stop, trip);
  const es = new EventSource(`/api/stops/${encodeURIComponent(stop)}/stream?trip=${encodeURIComponent(trip)}&limit=3`);
  let shown = null;
  es.onmessage = ev => {
    const board = JSON.parse(ev.data);
    $("pin-status").textContent = "";
    // The stream repeats every 2 s. Rewrite only on change so screen readers announce real updates.
    const key = boardKey(board.arrivals);
    if (key === shown) return;
    shown = key;
    if (!board.arrivals.length) {
      $("buses").replaceChildren(el("p", "empty", "No bus on this route with a reading yet."));
      return;
    }
    const list = document.createElement("div");
    list.className = "sd-list";
    for (const a of board.arrivals) {
      const item = document.createElement("section");
      item.className = "sd-item";
      const card = document.createElement("lega-bus-card");
      card.arrival = { ...a, at: board.generated_at };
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
    $("buses").replaceChildren();
    shown = null;
    $("pin-status").textContent = served ? "Updates stopped. Reload the page to try again." : stale;
  };
}

function distanceM(lat1, lon1, lat2, lon2) {
  const rad = Math.PI / 180, x = (lon2 - lon1) * rad * Math.cos((lat1 + lat2) / 2 * rad), y = (lat2 - lat1) * rad;
  return Math.round(Math.hypot(x, y) * 6371000);
}

function tripButton(stop, t) {
  const button = el("button", "app-card app-route-card pin-trip");
  button.type = "button";
  const badge = document.createElement("lega-route-badge");
  badge.setAttribute("route", t.route);
  const label = el("span");
  label.append(el("b", "", `Pin ${t.direction}`));
  button.append(badge, label);
  button.onclick = () => {
    const pin = { stop: stop.id, trip: t.trip, route: t.route, direction: t.direction, platform: platform(stop) };
    const old = pins.findIndex(p => p.stop === pin.stop && p.trip === pin.trip);
    if (old >= 0) pins.splice(old, 1);
    pins.unshift(pin);
    savePins();
    location.href = pinUrl(pin);
  };
  return button;
}

async function chooseStop(stop) {
  const trips = await (await fetch(`/api/stops/${encodeURIComponent(stop.id)}/trips`)).json();
  $("trips").hidden = false;
  $("trips-stop").textContent = platform(stop);
  $("trip-list").replaceChildren(...(trips.length ? trips.map(t => tripButton(stop, t)) : [el("p", "empty", "No route boards here.")]));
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
      $("nearby").replaceChildren(...near.map(({ s, m }) => {
        const button = el("button", "app-card pin-stop");
        button.type = "button";
        button.append(el("b", "", platform(s)), el("span", "sub", `${m} m`));
        button.onclick = () => chooseStop(s);
        return button;
      }));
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
