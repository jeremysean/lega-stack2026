import { svg } from "./dom.js";
import { articulated, levelClass } from "./format.js";

// A Transjakarta high-floor bus from the side, front on the left, ported from the semifinal mockup
// (make_mockups.py bus_icon): raked windshield, window band, two tall doors, roof pod and wheel arches.
// The front carriage (women's area) and the rear (mixed area) are each one solid colour, the level.
// An articulated bus (AB) has one carriage per area joined by a bellows. A single bus splits one body 36/64.
// The level word beside the glyph carries the meaning, so the glyph is hidden from screen readers.
const H = 34;
const SINGLE = 150;
const CARRIAGE = 104;
const BELLOWS = 8;
let uid = 0;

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
    const width = long ? CARRIAGE * 2 + BELLOWS : SINGLE;
    const root = svg("svg", { viewBox: `-5 -4 ${width + 10} ${H + 9}`, "aria-hidden": "true" });
    const add = (tag, attributes) => root.append(svg(tag, attributes));
    const glass = (x, y, w, h, rx = 1.2) => add("rect", { x, y, width: w, height: h, rx, class: "glass" });

    const carriage = ({ ox, bw, zones, front, rear, windows, doors, pod }) => {
      const id = `lega-bus-${uid++}`;
      const fr = front ? 7 : 1.5;
      const rr = rear ? 5 : 1.5;
      const d = `M${ox + fr},0 H${ox + bw - rr} Q${ox + bw},0 ${ox + bw},${rr} V${H - 3} Q${ox + bw},${H} ${ox + bw - 3},${H} `
        + `H${ox + 2} Q${ox},${H} ${ox},${H - 2} V${fr} Q${ox},0 ${ox + fr},0 Z`;
      const clip = svg("clipPath", { id });
      clip.append(svg("path", { d }));
      root.append(clip);
      add("rect", { x: ox + pod[0], y: -2.6, width: pod[1] - pod[0], height: 3.4, rx: 1.6, class: "pod" });
      let zx = ox;
      for (const [share, level] of zones) {
        add("rect", { x: zx, y: 0, width: bw * share, height: H, class: `body ${level}`, "clip-path": `url(#${id})` });
        zx += bw * share;
      }
      if (front) {
        add("path", { d: `M${ox + 2.6},5.2 Q${ox + 3},3.6 ${ox + 4.6},3.6 H${ox + 10.4} V24.5 H${ox + 1.9} Z`, class: "glass" });
        add("path", { d: `M${ox + 2},6.5 Q${ox - 3.4},6.5 ${ox - 3.4},11.5 V16`, class: "mirror" });
      }
      for (const [x0, x1] of windows) glass(ox + x0, 3.6, x1 - x0, 16.4);
      for (const x of doors) for (const leaf of [x, x + 4.8]) glass(ox + leaf, 3.6, 4.4, 26, 1);
      zx = ox;
      for (const [share] of zones.slice(0, -1)) {
        zx += bw * share;
        add("line", { x1: zx, y1: 0, x2: zx, y2: H, class: "split" });
      }
    };
    const wheel = cx => {
      add("path", { d: `M${cx - 6.6},${H} A6.6,6.6 0 0 1 ${cx + 6.6},${H} Z`, class: "arch" });
      add("circle", { cx, cy: H - 0.5, r: 5.2, class: "tyre" });
      add("circle", { cx, cy: H - 0.5, r: 2, class: "hub" });
    };

    if (!long) {
      carriage({
        ox: 0, bw: SINGLE, zones: [[0.36, women], [0.64, mixed]], front: true, rear: true, pod: [62, 104],
        windows: [[25.5, 38], [40, 51.5], [56.5, 67.5], [69.5, 79.5], [95.5, 112], [114, 130], [132, 145.5]],
        doors: [13.4, 82.4],
      });
      wheel(26);
      wheel(SINGLE - 28);
    } else {
      carriage({
        ox: 0, bw: CARRIAGE, zones: [[1, women]], front: true, rear: false, pod: [34, 70],
        windows: [[25.5, 40], [42, 56], [73.5, 86], [88, 101]], doors: [13.4, 60.2],
      });
      add("rect", { x: CARRIAGE, y: 3, width: BELLOWS, height: H - 6, class: "bellows" });
      for (const i of [2, 4, 6]) add("line", { x1: CARRIAGE + i, y1: 3, x2: CARRIAGE + i, y2: H - 3, class: "fold" });
      carriage({
        ox: CARRIAGE + BELLOWS, bw: CARRIAGE, zones: [[1, mixed]], front: false, rear: true, pod: [30, 66],
        windows: [[3, 16], [18, 31], [33, 46], [63.5, 77], [79, 92], [94, 99.5]], doors: [50.2],
      });
      wheel(24);
      wheel(CARRIAGE - 22);
      wheel(CARRIAGE + BELLOWS + CARRIAGE - 24);
    }
    this.replaceChildren(root);
  }
}

customElements.define("lega-bus-glyph", LegaBusGlyph);
