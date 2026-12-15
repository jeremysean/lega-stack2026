import { el } from "./dom.js";
import { strings } from "./strings.js";

// The label of one cabin area. The women's area is also marked by a pink stripe (CSS).
class LegaAreaBadge extends HTMLElement {
  static observedAttributes = ["area"];

  connectedCallback() {
    this.render();
  }

  attributeChangedCallback() {
    if (this.isConnected) this.render();
  }

  render() {
    const area = this.getAttribute("area") === "women" ? "women" : "mixed";
    this.dataset.area = area;
    this.replaceChildren(el("span", "lega-area", strings(this).areas[area]));
  }
}

customElements.define("lega-area-badge", LegaAreaBadge);
