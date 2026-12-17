import { el } from "./dom.js";

// A route number in its line colour: 2A and 2 are both line 2. The number is the text, so colour is only a cue.
class LegaRouteBadge extends HTMLElement {
  static observedAttributes = ["route"];

  connectedCallback() {
    this.render();
  }

  attributeChangedCallback() {
    if (this.isConnected) this.render();
  }

  render() {
    const route = this.getAttribute("route") ?? "";
    this.dataset.line = /^\d+/.exec(route)?.[0] ?? "";
    this.replaceChildren(el("span", "route-text", route));
  }
}

customElements.define("lega-route-badge", LegaRouteBadge);
