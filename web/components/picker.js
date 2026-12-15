import { el } from "./dom.js";
import { findItem } from "./search.js";

let count = 0;

// A search box over a long list (527 platforms in the demo): type part of a name and the browser's own
// suggestion list narrows down. Set `items` ([{ value, label }]) and `value`. A choice fires `pick`
// with the value in `detail`. Attributes: label (accessible name) and placeholder.
class LegaPicker extends HTMLElement {
  static observedAttributes = ["label", "placeholder"];

  #items = [];
  #value = "";
  #input = el("input");
  #list = el("datalist");

  connectedCallback() {
    if (this.#input.isConnected) return;
    this.#list.id = `lega-picker-${++count}`;
    this.#input.type = "search";
    this.#input.autocomplete = "off";
    this.#input.setAttribute("list", this.#list.id);
    // A full label is a choice, whether typed or taken from the browser's list.
    this.#input.addEventListener("input", () => this.#choose(false, false));
    this.#input.addEventListener("keydown", ev => { if (ev.key === "Enter") this.#choose(true, true); });
    // Leaving the box with half a name puts the current choice back.
    this.#input.addEventListener("change", () => this.#choose(false, true));
    // Selecting the text lets the next keystroke replace the current choice.
    this.#input.addEventListener("focus", () => this.#input.select());
    this.append(this.#input, this.#list);
    this.#sync();
  }

  attributeChangedCallback(name, _, value) {
    if (name === "label") this.#input.setAttribute("aria-label", value ?? "");
    else this.#input.placeholder = value ?? "";
  }

  set items(items) {
    this.#items = items;
    this.#list.replaceChildren(...items.map(item => {
      const option = el("option");
      option.value = item.label;
      return option;
    }));
    this.#sync();
  }

  set value(value) {
    this.#value = value;
    this.#sync();
  }

  get value() {
    return this.#value;
  }

  #sync() {
    this.#input.value = this.#items.find(item => item.value === this.#value)?.label ?? "";
  }

  #choose(partial, restore) {
    const item = findItem(this.#items, this.#input.value, partial);
    if (!item) {
      if (restore) this.#sync();
      return;
    }
    if (item.value !== this.#value) {
      this.#value = item.value;
      this.dispatchEvent(new CustomEvent("pick", { detail: item.value }));
    }
    this.#sync();
  }
}

customElements.define("lega-picker", LegaPicker);
