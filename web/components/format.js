// Pure helpers for the bus stop screen. No DOM, so tests/format.test.mjs can run them in Node.

// A reading older than 5 min shows as stale, older than 15 min as no recent data (plan 3.10).
export const STALE_S = 300;
export const NO_DATA_S = 900;

// The CSS class that colours a level: l1 seats, l2 standing, l3 crowded, l4 full, l0 nothing to show.
export const LEVEL_CLASS = { SEATS_AVAILABLE: "l1", STANDING: "l2", CROWDED: "l3", FULL: "l4" };
export const levelClass = level => LEVEL_CLASS[level] ?? "l0";

export const levelState = seconds =>
  seconds > NO_DATA_S ? "nodata" : seconds > STALE_S ? "stale" : "fresh";

// Only the articulated bus (AB) has two carriages. The other types are drawn as one body.
export const articulated = busType => busType === "AB";

// The API names a direction "Toward Kota". The screen says just "Kota", under an "Arah" column.
export const place = direction => direction.replace(/^Toward /, "");

// Two arrivals with the same key draw the same row, so the screen skips a redraw.
export const rowKey = a =>
  [a.bus_id, a.route, a.eta_min, a.bus_type, a.levels.bus, a.levels.women, a.levels.mixed,
    a.measured_at_stop, levelState(a.measured_ago_s), a.doors].join("|");

// What a passenger sees of a list of arrivals. A screen that rewrites only when this changes needs an empty
// list to differ from "nothing drawn yet", so an empty list has a key of its own.
export const boardKey = arrivals =>
  arrivals.length ? arrivals.map(a => `${rowKey(a)}|${a.stops_away}|${a.tier}`).join("\n") : "empty";

// The clock time a bus arrives, "17:47", `minutes` from now in Jakarta time.
export const clockAt = (minutes, from = new Date()) =>
  new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Jakarta", hour: "2-digit", minute: "2-digit", hourCycle: "h23" })
    .format(new Date(from.getTime() + minutes * 60000));

// "17:45 WIB | Selasa, 24 November", the clock bar of a Transjakarta bus stop screen.
export const formatClock = (date = new Date()) => {
  const part = Object.fromEntries(
    new Intl.DateTimeFormat("id-ID", {
      timeZone: "Asia/Jakarta", weekday: "long", day: "numeric", month: "long",
      hour: "2-digit", minute: "2-digit", hourCycle: "h23",
    }).formatToParts(date).map(p => [p.type, p.value]),
  );
  return `${part.hour}:${part.minute} WIB | ${part.weekday}, ${part.day} ${part.month}`;
};
