import { el } from "./dom.js";
import { strings } from "./strings.js";

// Every screen fed by simulated data says so (AGENTS.md).
class LegaSimBanner extends HTMLElement {
  connectedCallback() {
    this.replaceChildren(el("div", "sim-banner", strings(this).banner));
  }
}

customElements.define("lega-sim-banner", LegaSimBanner);
