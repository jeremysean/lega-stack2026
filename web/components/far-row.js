import "./level.js";
import "./route-badge.js";
import { el, svg } from "./dom.js";
import { person } from "./area-badge.js";
import { levelClass, levelState, place } from "./format.js";
import { meter } from "./meter.js";
import { strings } from "./strings.js";

// One bus for a screen read from far away (halte.html?far=1, plan 8.3). The level is the largest thing in
// the row: a block per area with a pictogram, the level word and the bar count. Bus number and last bus
// stop are a small second line that only reads up close.
class LegaFarRow extends HTMLElement {
  set arrival(arrival) {
    this._arrival = arrival;
    this.render();
  }

  render() {
    const a = this._arrival;
    if (!a) return;
    const t = strings(this);
    const state = levelState(a.measured_ago_s);
    const nodata = state === "nodata";

    const block = (level, area) => {
      const node = el("div", `far-block ${nodata ? "l0" : levelClass(level)}`);
      if (area) {
        const icon = svg("svg", { viewBox: area === "women" ? "0 0 8 16" : "0 0 17 16", role: "img", "aria-label": t.areas[area] });
        icon.append(...person(0, area === "women"), ...(area === "women" ? [] : person(9, true)));
        node.append(icon);
      }
      const word = document.createElement("lega-level");
      word.setAttribute("level", level ?? "");
      word.setAttribute("state", state);
      node.append(word);
      if (!nodata) node.append(meter(level));
      return node;
    };

    const blocks = el("div", "far-blocks");
    if (a.tier === "T2" || nodata) {
      // A T2 bus has no level per area, so one block says the level, marked as an estimate.
      const whole = block(a.levels.bus);
      if (!nodata) whole.append(el("span", "far-tag", t.estimateShort));
      blocks.append(whole);
    } else {
      blocks.append(block(a.levels.women, "women"), block(a.levels.mixed, "mixed"));
    }

    const route = document.createElement("lega-route-badge");
    route.setAttribute("route", a.route);
    const main = el("div", "far-main");
    main.append(
      el("div", "far-to", place(a.direction)),
      blocks,
      el("div", "far-sub", `${a.bus_id} · ${t.measuredAt} ${a.measured_at_stop}`),
    );
    const eta = el("div", "far-eta");
    eta.append(el("span", "far-min", a.eta_min), el("span", "far-unit", t.min));

    this.dataset.state = state;
    this.setAttribute("role", "row");
    this.replaceChildren(route, main, eta);
  }
}

customElements.define("lega-far-row", LegaFarRow);
