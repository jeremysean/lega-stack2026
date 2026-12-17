import "./area-badge.js";
import "./bus-glyph.js";
import "./level.js";
import "./measured-at.js";
import "./route-badge.js";
import { el, svg } from "./dom.js";
import { clockAt, levelClass, levelState, place } from "./format.js";
import { strings } from "./strings.js";

// One bus of the phone "Stop Details" list, drawn from the semifinal mockup (fig4_app_screens.png): bus icon,
// route and plate chips, the destination, the arrival in minutes and clock time, then a dashed rule and
// Lega's crowding row. Set `arrival` to an item of the arrivals board. `arrival.doors` says where to wait.
const BARS = { SEATS_AVAILABLE: 1, STANDING: 2, CROWDED: 3, FULL: 4 };

const make = (tag, attributes) => {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  return node;
};

const busIcon = () => {
  const icon = svg("svg", { viewBox: "0 0 16 19", class: "sd-bus-icon", "aria-hidden": "true" });
  icon.append(
    svg("rect", { x: 0.5, y: 0.5, width: 15, height: 16, rx: 3 }),
    svg("rect", { x: 3, y: 3, width: 10, height: 6.5, rx: 1.2, class: "lit" }),
    svg("rect", { x: 2.5, y: 11.5, width: 2.4, height: 1.8, rx: 0.6, class: "lit" }),
    svg("rect", { x: 11.1, y: 11.5, width: 2.4, height: 1.8, rx: 0.6, class: "lit" }),
    svg("rect", { x: 2.5, y: 16, width: 3, height: 2.5, rx: 0.8 }),
    svg("rect", { x: 10.5, y: 16, width: 3, height: 2.5, rx: 0.8 }),
  );
  return icon;
};

// Four bars, as many filled as the level. The word beside it says the same, so colour is never alone.
const meter = level => {
  const bars = el("span", "mini-meter");
  bars.setAttribute("aria-hidden", "true");
  for (let i = 0; i < 4; i++) {
    const bar = el("span", `bar ${i < (BARS[level] ?? 0) ? levelClass(level) : "off"}`);
    bar.style.height = `${5 + i * 3}px`;
    bars.append(bar);
  }
  return bars;
};

class LegaBusCard extends HTMLElement {
  set arrival(arrival) {
    this._arrival = arrival;
    // The language comes from an ancestor, so a card that is not on the page yet draws on connect.
    if (this.isConnected) this.render();
  }

  connectedCallback() {
    // A page script can set `arrival` before this module has defined the element. Run that value through the setter.
    if (Object.hasOwn(this, "arrival")) {
      this._arrival = this.arrival;
      delete this.arrival;
    }
    this.render();
  }

  render() {
    const a = this._arrival;
    if (!a) return;
    const t = strings(this);
    const state = levelState(a.measured_ago_s);
    const nodata = state === "nodata";
    const whole = a.tier === "T2";
    this.dataset.state = state;

    const tags = el("div", "sd-tags");
    tags.append(busIcon(), make("lega-route-badge", { route: a.route }), make("lega-route-badge", { route: a.route, label: a.bus_id }));
    const dest = el("div", "sd-dest");
    dest.append(el("span", "sd-last", t.destination), el("b", "", place(a.direction)));
    const hint = el("div", "sd-hint", [t.stopsAway(a.stops_away), a.doors ? t.doors(a.doors) : null].filter(Boolean).join(" · "));
    const eta = el("div", a.eta_min <= 0 ? "sd-eta now" : "sd-eta");
    if (a.eta_min <= 0) {
      eta.append(el("span", "sd-now", t.now));
    } else {
      const mins = el("span", "sd-mins", String(a.eta_min));
      mins.append(el("small", "", t.min));
      eta.append(el("span", "sd-lab", t.eta), mins, el("span", "sd-clock", clockAt(a.eta_min)));
    }

    const word = el("div", "sd-word");
    const glyph = make("lega-bus-glyph", { type: a.bus_type, women: whole ? a.levels.bus : a.levels.women, mixed: whole ? a.levels.bus : a.levels.mixed, state });
    word.append(glyph, make("lega-level", { level: a.levels.bus, state }), ...(nodata ? [] : [meter(a.levels.bus)]));
    const chips = el("div", "sd-chips");
    // A T2 bus has no level per area, so one chip says the level is an estimate for the whole bus.
    if (whole) chips.append(el("span", `lega-chip ${nodata ? "l0" : levelClass(a.levels.bus)}`, nodata ? t.noData : t.estimate));
    else chips.append(...["women", "mixed"].map(area => make("lega-area-badge", { area, level: a.levels[area], state })));
    const at = el("div", "sd-at");
    at.append(el("span", "sd-lab", t.measuredAt), make("lega-measured-at", { stop: a.measured_at_stop, state }));
    const crowd = el("div", "sd-crowd");
    const levels = el("div", "sd-levels");
    levels.append(word, chips);
    crowd.append(levels, at);

    this.replaceChildren(tags, dest, hint, eta, crowd);
  }
}

customElements.define("lega-bus-card", LegaBusCard);
