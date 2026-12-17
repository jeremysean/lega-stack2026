import "./level.js";
import { el, svg } from "./dom.js";
import { levelClass } from "./format.js";
import { meter } from "./meter.js";
import { strings } from "./strings.js";

// One cabin area as a chip: a pictogram (a woman for the women's area, a man and a woman for the mixed
// area), then the level word, and the bar count when the `bars` attribute is set. The chip is tinted by level.
export const person = (x, woman) => [
  svg("circle", { cx: x + 4, cy: 3, r: 2.4 }),
  woman
    ? svg("path", { d: `M${x + 4} 6.6L${x + 0.2} 15H${x + 7.8}Z` })
    : svg("rect", { x: x + 1.8, y: 6.6, width: 4.4, height: 8.4, rx: 1.4 }),
];

class LegaAreaBadge extends HTMLElement {
  static observedAttributes = ["area", "level", "state", "bars"];

  connectedCallback() {
    this.render();
  }

  attributeChangedCallback() {
    if (this.isConnected) this.render();
  }

  render() {
    const area = this.getAttribute("area") === "women" ? "women" : "mixed";
    const state = this.getAttribute("state") || "fresh";
    const chip = el("span", `lega-chip ${state === "nodata" ? "l0" : levelClass(this.getAttribute("level"))}`);
    const icon = svg("svg", { viewBox: area === "women" ? "0 0 8 16" : "0 0 17 16", role: "img", "aria-label": strings(this).areas[area] });
    icon.append(...person(0, area === "women"), ...(area === "women" ? [] : person(9, true)));
    const level = document.createElement("lega-level");
    level.setAttribute("level", this.getAttribute("level") ?? "");
    level.setAttribute("state", state);
    chip.append(icon, level);
    if (this.hasAttribute("bars") && state !== "nodata") chip.append(meter(this.getAttribute("level")));
    this.replaceChildren(chip);
  }
}

customElements.define("lega-area-badge", LegaAreaBadge);
