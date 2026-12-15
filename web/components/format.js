// Pure helpers for the bus stop screen. No DOM, so tests/format.test.mjs can run them in Node.

// A reading older than 5 min shows as stale, older than 15 min as no recent data (plan 3.10).
export const STALE_S = 300;
export const NO_DATA_S = 900;

export const LEVELS = {
  SEATS_AVAILABLE: { bars: 1, cls: "l1" },
  STANDING: { bars: 2, cls: "l2" },
  CROWDED: { bars: 3, cls: "l3" },
  FULL: { bars: 4, cls: "l4" },
};

export const agoMinutes = seconds => Math.max(1, Math.round(seconds / 60));

export const levelState = seconds =>
  seconds > NO_DATA_S ? "nodata" : seconds > STALE_S ? "stale" : "fresh";

// The API names a direction "Toward Kota". The screen says "Arah Kota" in its own language.
export const place = direction => direction.replace(/^Toward /, "");

// Two arrivals with the same key draw the same row, so the screen skips a redraw.
// ago is in whole minutes, because the seconds change on every update.
export const rowKey = a =>
  [a.bus_id, a.route, a.eta_min, a.stops_away, a.levels.women, a.levels.mixed,
    a.measured_at_stop, agoMinutes(a.measured_ago_s), levelState(a.measured_ago_s), a.doors].join("|");
