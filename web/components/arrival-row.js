import "./area-badge.js";
import "./bus-glyph.js";
import "./level.js";
import "./measured-at.js";
import "./route-badge.js";
import { el } from "./dom.js";
import { levelClass, levelState, place } from "./format.js";
import { strings } from "./strings.js";

// One bus as a row of the bus stop table (plan 8.2, large variant): Rute, Arah, Kepadatan (the bus with its
// level word and a chip per area), Halte Terakhir, No Bus and Estimasi. Set `arrival` to an item of the arrivals board.
// `arrival.doors`, when set, says where to wait, for a screen over several door groups.
class LegaArrivalRow extends HTMLElement {
  set arrival(arrival) {
    this._arrival = arrival;
    this.render();
  }

  render() {
    const a = this._arrival;
    if (!a) return;
    const t = strings(this);
    const state = levelState(a.measured_ago_s);
    const make = (tag, attributes) => {
      const node = document.createElement(tag);
      for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
      return node;
    };
    const cell = (className, ...children) => {
      const node = el("div", `lega-cell ${className}`);
      node.setAttribute("role", "cell");
      node.append(...children);
      return node;
    };
    const area = name => make("lega-area-badge", { area: name, level: a.levels[name], state });

    const dest = place(a.direction);
    const to = el("div", `lega-to${dest.length > 22 ? " long" : ""}`, dest);
    if (a.doors) to.append(el("span", "lega-door", t.doors(a.doors)));
    const bus = el("div", "lega-bus");
    bus.append(
      make("lega-bus-glyph", { type: a.bus_type, women: a.levels.women, mixed: a.levels.mixed, state }),
      make("lega-level", { level: a.levels.bus, state }),
    );
    const chips = el("div", "lega-chips");
    // A T2 bus has no level per area, so one chip says the level is an estimate for the whole bus.
    if (a.tier === "T2") {
      const nodata = state === "nodata";
      chips.append(el("span", `lega-chip ${nodata ? "l0" : levelClass(a.levels.bus)}`, nodata ? t.noData : t.estimate));
    } else {
      chips.append(area("women"), area("mixed"));
    }

    this.dataset.state = state;
    this.setAttribute("role", "row");
    this.replaceChildren(
      cell("lega-route", make("lega-route-badge", { route: a.route })),
      cell("lega-dest", to),
      cell("lega-density", bus, chips),
      cell("lega-last", make("lega-measured-at", { stop: a.measured_at_stop, state })),
      cell("lega-plate-cell", el("span", "lega-plate", a.bus_id)),
      cell("lega-eta", el("span", "lega-min", a.eta_min), el("span", "lega-unit", t.min)),
    );
  }
}

customElements.define("lega-arrival-row", LegaArrivalRow);
