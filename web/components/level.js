import { el } from "./dom.js";
import { LEVELS } from "./format.js";
import { strings } from "./strings.js";

// A level as a bar count and a word. Colour never carries the meaning alone (plan 8.1).
// state: fresh, stale (dimmed by CSS) or nodata (no bars, just the words).
class LegaLevel extends HTMLElement {
  static observedAttributes = ["level", "state"];

  connectedCallback() {
    this.render();
  }

  attributeChangedCallback() {
    if (this.isConnected) this.render();
  }

  render() {
    const level = LEVELS[this.getAttribute("level")];
    const state = this.getAttribute("state") || "fresh";
    const t = strings(this);
    this.dataset.state = state;
    if (!level || state === "nodata") {
      this.replaceChildren(el("span", "lega-word lega-nodata", t.noData));
      return;
    }
    const bars = el("span", "lega-bars");
    bars.setAttribute("aria-hidden", "true");
    for (let i = 0; i < 4; i++) bars.append(el("span", `bar ${i < level.bars ? level.cls : "off"}`));
    this.replaceChildren(el("span", `lega-word t-${level.cls}`, t.levels[this.getAttribute("level")]), bars);
  }
}

customElements.define("lega-level", LegaLevel);
