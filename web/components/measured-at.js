import { agoMinutes } from "./format.js";
import { strings } from "./strings.js";

// "Diukur di Karet, 1 mnt lalu". A stale reading adds a note, so the passenger knows it may have changed.
class LegaMeasuredAt extends HTMLElement {
  static observedAttributes = ["stop", "ago-s", "state"];

  connectedCallback() {
    this.render();
  }

  attributeChangedCallback() {
    if (this.isConnected) this.render();
  }

  render() {
    const t = strings(this);
    const text = t.measured(this.getAttribute("stop") ?? "", agoMinutes(Number(this.getAttribute("ago-s"))));
    this.textContent = this.getAttribute("state") === "stale" ? `${text} · ${t.stale}` : text;
  }
}

customElements.define("lega-measured-at", LegaMeasuredAt);
