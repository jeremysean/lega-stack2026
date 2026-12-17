import { el } from "./dom.js";

// A route number in its line colour: 2A and 2 are both line 2. The number is the text, so colour is only a cue.
// `label` swaps the text, for a bus plate drawn in the colour of its line.
class LegaRouteBadge extends HTMLElement {
  static observedAttributes = ["route", "label"];

  connectedCallback() {
    this.render();
  }

  attributeChangedCallback() {
    if (this.isConnected) this.render();
  }

  render() {
    const route = this.getAttribute("route") ?? "";
    this.dataset.line = /^\d+/.exec(route)?.[0] ?? "";
    this.replaceChildren(el("span", "route-text", this.getAttribute("label") ?? route));
  }
}

customElements.define("lega-route-badge", LegaRouteBadge);
