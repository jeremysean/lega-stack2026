import { strings } from "./strings.js";

// A level as its word, coloured by CSS from data-level. The word always carries the meaning (plan 8.1).
// state: fresh, stale (dimmed by the row) or nodata ("Tidak ada data").
class LegaLevel extends HTMLElement {
  static observedAttributes = ["level", "state"];

  connectedCallback() {
    this.render();
  }

  attributeChangedCallback() {
    if (this.isConnected) this.render();
  }

  render() {
    const level = this.getAttribute("level");
    const state = this.getAttribute("state") || "fresh";
    const t = strings(this);
    this.dataset.level = level ?? "";
    this.dataset.state = state;
    this.textContent = state !== "nodata" && Object.hasOwn(t.levels, level) ? t.levels[level] : t.noData;
  }
}

customElements.define("lega-level", LegaLevel);
