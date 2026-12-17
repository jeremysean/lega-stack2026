import assert from "node:assert/strict";
import test from "node:test";

// The components only need a few DOM calls. This stand-in records them, so the card's own choices can be checked
// without a browser: which chips it draws, which words, how many bars.
class Node {
  constructor(tag) {
    this.tag = tag;
    this.attrs = new Map();
    this.children = [];
    this.style = {};
    this.dataset = {};
    this.className = "";
    this.own = "";
  }
  setAttribute(name, value) { this.attrs.set(name, String(value)); }
  getAttribute(name) { return this.attrs.has(name) ? this.attrs.get(name) : null; }
  hasAttribute(name) { return this.attrs.has(name); }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  set textContent(text) { this.children = []; this.own = String(text); }
  get textContent() { return this.own + this.children.map(c => (typeof c === "string" ? c : c.textContent)).join(""); }
  find(predicate, found = []) {
    for (const c of this.children) if (typeof c !== "string") { if (predicate(c)) found.push(c); c.find(predicate, found); }
    return found;
  }
  all(tag) { return this.find(n => n.tag === tag); }
  withClass(name) { return this.find(n => n.className.split(" ").includes(name)); }
}

const registry = new Map();
globalThis.HTMLElement = class extends Node {};
globalThis.customElements = { define: (name, cls) => registry.set(name, cls) };
globalThis.document = { createElement: tag => new Node(tag), createElementNS: (_, tag) => new Node(tag) };

await import("../web/components/bus-card.js");

const drawn = (name, lang, setup) => {
  const node = new (registry.get(name))();
  node.isConnected = true;
  node.closest = () => ({ lang });
  setup(node);
  node.connectedCallback();
  return node;
};

const arrival = (extra = {}) => ({
  bus_id: "TJ-201", route: "2A", direction: "Toward Pulo Gadung", eta_min: 2, stops_away: 3, tier: "T1", bus_type: "SB",
  levels: { bus: "CROWDED", women: "CROWDED", mixed: "STANDING" }, measured_at_stop: "Tosari", measured_ago_s: 30,
  doors: "A", at: "2026-12-17T10:45:00Z", ...extra,
});
const card = (a, lang = "en") => drawn("lega-bus-card", lang, node => { node._arrival = a; });
const filled = node => node.withClass("bar").filter(bar => !bar.className.includes("off")).length;

test("a fresh bus shows its plates, the arrival with a clock time, a level with its bars and a chip per area", () => {
  const node = card(arrival());
  const [route, plate] = node.all("lega-route-badge");
  assert.equal(route.getAttribute("route"), "2A");
  assert.equal(plate.getAttribute("label"), "TJ-201");
  assert.equal(plate.getAttribute("route"), "2A");
  const eta = node.withClass("sd-eta")[0];
  assert.match(eta.textContent, /Estimated Arrival/);
  // The clock adds the minutes to the board's own time: 17:45 in Jakarta plus 2 min.
  assert.match(eta.textContent, /17:47/);
  assert.equal(node.all("lega-level")[0].getAttribute("level"), "CROWDED");
  assert.equal(filled(node.withClass("sd-word")[0]), 3);
  const areas = node.all("lega-area-badge");
  assert.deepEqual(areas.map(a => a.getAttribute("area")), ["women", "mixed"]);
  assert.ok(areas.every(a => a.hasAttribute("bars")), "each area chip asks for its bar count");
  assert.equal(node.withClass("sd-hint")[0].textContent, "3 stops away · Platform A");
});

test("a bus that is due says Now and prints no clock time", () => {
  const eta = card(arrival({ eta_min: 0 })).withClass("sd-eta")[0];
  assert.equal(eta.textContent, "Now");
});

test("the text follows the language of the page", () => {
  const eta = card(arrival(), "id").withClass("sd-eta")[0];
  assert.match(eta.textContent, /Perkiraan tiba/);
});

test("a whole-bus estimate draws one chip and no area chips", () => {
  const node = card(arrival({ tier: "T2" }));
  assert.equal(node.all("lega-area-badge").length, 0);
  assert.match(node.withClass("lega-chip")[0].textContent, /Whole-bus estimate/);
});

test("a stale reading is marked and a reading past 15 min has no level bars", () => {
  const stale = card(arrival({ measured_ago_s: 400 }));
  assert.equal(stale.dataset.state, "stale");
  assert.equal(stale.all("lega-measured-at")[0].getAttribute("state"), "stale");
  const gone = card(arrival({ measured_ago_s: 1000 }));
  assert.equal(gone.dataset.state, "nodata");
  assert.equal(gone.withClass("mini-meter").length, 0);
  assert.equal(gone.all("lega-level")[0].getAttribute("state"), "nodata");
  assert.equal(gone.all("lega-area-badge").length + gone.withClass("lega-chip").length, 0);
});

test("an area chip with the bars attribute draws as many bars as its level", () => {
  const badge = drawn("lega-area-badge", "en", node => {
    node.setAttribute("area", "women");
    node.setAttribute("level", "FULL");
    node.setAttribute("bars", "");
  });
  assert.equal(filled(badge), 4);
  const plain = drawn("lega-area-badge", "en", node => {
    node.setAttribute("area", "mixed");
    node.setAttribute("level", "FULL");
  });
  assert.equal(plain.withClass("mini-meter").length, 0);
});
