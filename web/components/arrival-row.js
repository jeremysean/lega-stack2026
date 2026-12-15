import "./area-badge.js";
import "./level.js";
import "./measured-at.js";
import { el } from "./dom.js";
import { levelState, place } from "./format.js";
import { strings } from "./strings.js";

// One bus: route, minutes, and the level of each area (plan 8.2, large variant for the bus stop screen).
// Set `arrival` to an item of the arrivals board. `arrival.doors`, when set, says where to wait.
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

    const bus = el("div", "lega-bus");
    bus.append(el("span", "badge", a.route), el("span", "mins", `${a.eta_min} ${t.min}`));

    const area = name => {
      const column = el("div", `lega-area-col ${name}`);
      const badge = document.createElement("lega-area-badge");
      badge.setAttribute("area", name);
      const level = document.createElement("lega-level");
      level.setAttribute("level", a.levels[name]);
      level.setAttribute("state", state);
      column.append(badge, level);
      return column;
    };

    const measured = document.createElement("lega-measured-at");
    measured.setAttribute("stop", a.measured_at_stop);
    measured.setAttribute("ago-s", a.measured_ago_s);
    measured.setAttribute("state", state);
    const where = [`${t.toward} ${place(a.direction)}`, a.doors && t.doors(a.doors), t.stopsAway(a.stops_away)];
    const meta = el("div", "lega-meta");
    meta.append(el("span", "", where.filter(Boolean).join(" · ")), measured);

    this.replaceChildren(bus, area("women"), area("mixed"), meta);
  }
}

customElements.define("lega-arrival-row", LegaArrivalRow);
