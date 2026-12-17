import { el } from "./dom.js";
import { levelClass } from "./format.js";

const BARS = { SEATS_AVAILABLE: 1, STANDING: 2, CROWDED: 3, FULL: 4 };

// Four bars, as many filled as the level. The word beside it says the same, so colour is never alone.
// Bar heights are shares of the meter, so CSS sets how tall the meter is.
export const meter = level => {
  const bars = el("span", "mini-meter");
  bars.setAttribute("aria-hidden", "true");
  for (let i = 0; i < 4; i++) {
    const bar = el("span", `bar ${i < (BARS[level] ?? 0) ? levelClass(level) : "off"}`);
    bar.style.height = `${(i + 2) * 20}%`;
    bars.append(bar);
  }
  return bars;
};
