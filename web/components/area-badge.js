import "./level.js";
import { el, svg } from "./dom.js";
import { levelClass } from "./format.js";
import { meter } from "./meter.js";
import { strings } from "./strings.js";

// One cabin area as a chip: a pictogram (a woman for the women's area, a man and a woman for the mixed
// area), then the level word, and the bar count when the `bars` attribute is set. The chip is tinted by level.
// Each pictogram is a head and shoulders silhouette on a 16 by 16 grid. The woman has a bob, the man short hair.
export const person = (x, woman) => [
  woman
    ? svg("path", { d: `M${x + 8} 1.4C${x + 4.9} 1.4 ${x + 3.2} 3.6 ${x + 3.2} 6.2c0 1.5-.4 2.6-1.1 3.4h11.8c-.7-.8-1.1-1.9-1.1-3.4 0-2.6-1.7-4.8-4.8-4.8z` })
    : svg("circle", { cx: x + 8, cy: 5.6, r: 3.6 }),
  svg("path", { d: `M${x + 1.2} 15.6c0-2.7 2.7-4.2 6.8-4.2s6.8 1.5 6.8 4.2z` }),
];

// The icon of one cabin area: the woman for the women's area, a man and a woman for the mixed area.
export const areaIcon = (area, label) => {
  const icon = svg("svg", { viewBox: area === "women" ? "0 0 16 16" : "0 0 31 16", role: "img", "aria-label": label });
  icon.append(...person(0, area === "women"), ...(area === "women" ? [] : person(15, true)));
  return icon;
};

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
    const icon = areaIcon(area, strings(this).areas[area]);
    const level = document.createElement("lega-level");
    level.setAttribute("level", this.getAttribute("level") ?? "");
    level.setAttribute("state", state);
    chip.append(icon, level);
    if (this.hasAttribute("bars") && state !== "nodata") chip.append(meter(this.getAttribute("level")));
    this.replaceChildren(chip);
  }
}

customElements.define("lega-area-badge", LegaAreaBadge);
