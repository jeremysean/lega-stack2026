import { svg } from "./dom.js";
import { articulated, levelClass } from "./format.js";

// A bus drawn from the side, front on the left. The front is coloured by the level of the women's area and
// the rear by the mixed area, as in the semifinal mockup. An articulated bus (AB) has a carriage for each.
// The level word beside it carries the meaning, so the glyph is hidden from screen readers.
const R = 5;
const TOP = 2;
const HEIGHT = 20;

class LegaBusGlyph extends HTMLElement {
  static observedAttributes = ["type", "women", "mixed", "state"];

  connectedCallback() {
    this.render();
  }

  attributeChangedCallback() {
    if (this.isConnected) this.render();
  }

  render() {
    const nodata = this.getAttribute("state") === "nodata";
    const women = nodata ? "l0" : levelClass(this.getAttribute("women"));
    const mixed = nodata ? "l0" : levelClass(this.getAttribute("mixed"));
    const long = articulated(this.getAttribute("type"));
    const front = long ? 62 : 34;
    const rear = long ? 62 : 58;
    const gap = long ? 8 : 0;
    const width = front + gap + rear;

    const root = svg("svg", { viewBox: `0 0 ${width} 26`, "aria-hidden": "true" });
    // Rounded outside, square where the two parts meet.
    const part = (x, w, round, level) => {
      root.append(svg("rect", { x, y: TOP, width: w, height: HEIGHT, rx: R, class: `body ${level}` }));
      root.append(svg("rect", { x: round === "left" ? x + w - R : x, y: TOP, width: R, height: HEIGHT, class: `body ${level}` }));
      for (let wx = x + 7; wx + 8 < x + w - 4; wx += 12) {
        root.append(svg("rect", { x: wx, y: 6, width: 8, height: 7, rx: 1, class: "window" }));
      }
      for (const cx of [x + 12, x + w - 12]) root.append(svg("circle", { cx, cy: 22, r: 3.4, class: "wheel" }));
    };
    part(0, front, "left", women);
    if (long) root.append(svg("rect", { x: front, y: 8, width: gap, height: 12, class: "joint" }));
    part(front + gap, rear, "right", mixed);
    this.replaceChildren(root);
  }
}

customElements.define("lega-bus-glyph", LegaBusGlyph);
