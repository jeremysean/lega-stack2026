import { el } from "./dom.js";
import { strings } from "./strings.js";

// The "Halte Terakhir" cell: the stop where the reading was taken. A stale reading adds a note, so the
// passenger knows the level may have changed since.
class LegaMeasuredAt extends HTMLElement {
  static observedAttributes = ["stop", "state"];

  connectedCallback() {
    this.render();
  }

  attributeChangedCallback() {
    if (this.isConnected) this.render();
  }

  render() {
    const stale = this.getAttribute("state") === "stale";
    this.replaceChildren(this.getAttribute("stop") ?? "", ...(stale ? [el("span", "lega-note", strings(this).stale)] : []));
  }
}

customElements.define("lega-measured-at", LegaMeasuredAt);
