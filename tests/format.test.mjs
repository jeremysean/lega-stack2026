import assert from "node:assert/strict";
import test from "node:test";

import { articulated, boardKey, clockAt, formatClock, levelClass, levelState, place, rowKey } from "../web/components/format.js";

test("a reading is fresh for 5 min, stale until 15 min, then gone", () => {
  assert.equal(levelState(0), "fresh");
  assert.equal(levelState(300), "fresh");
  assert.equal(levelState(301), "stale");
  assert.equal(levelState(900), "stale");
  assert.equal(levelState(901), "nodata");
});

test("each level has a colour class, and anything else has none to show", () => {
  assert.equal(levelClass("SEATS_AVAILABLE"), "l1");
  assert.equal(levelClass("FULL"), "l4");
  assert.equal(levelClass("EMPTY"), "l0");
  assert.equal(levelClass(null), "l0");
});

test("only the articulated bus is drawn with two carriages", () => {
  assert.equal(articulated("AB"), true);
  for (const type of ["SB", "MB", "MAXI", "LE"]) assert.equal(articulated(type), false);
});

test("the direction loses the English word the API adds", () => {
  assert.equal(place("Toward Kali Besar Barat"), "Kali Besar Barat");
  assert.equal(place("Kota"), "Kota");
});

test("a row is redrawn only when something it shows changes", () => {
  const bus = { bus_id: "1-R07-004", route: "1", eta_min: 3, bus_type: "AB", measured_at_stop: "Karet",
    measured_ago_s: 70, levels: { bus: "STANDING", women: "STANDING", mixed: "CROWDED" }, doors: "" };
  assert.equal(rowKey(bus), rowKey({ ...bus, measured_ago_s: 250 }));
  assert.notEqual(rowKey(bus), rowKey({ ...bus, levels: { ...bus.levels, women: "FULL" } }));
  assert.notEqual(rowKey(bus), rowKey({ ...bus, measured_ago_s: 400 }));
  assert.notEqual(rowKey(bus), rowKey({ ...bus, eta_min: 2 }));
  assert.notEqual(rowKey(bus), rowKey({ ...bus, doors: "D-E-F" }));
});

test("the clock reads Jakarta time, in Indonesian, as on a Transjakarta screen", () => {
  assert.equal(formatClock(new Date("2026-11-24T10:45:00Z")), "17:45 WIB | Selasa, 24 November");
  // 17:05 UTC is five past midnight in Jakarta, already the next day.
  assert.equal(formatClock(new Date("2026-11-24T17:05:00Z")), "00:05 WIB | Rabu, 25 November");
});

test("an arrival shows as a Jakarta clock time, minutes from now", () => {
  const from = new Date("2026-12-17T10:45:00Z");
  assert.equal(clockAt(0, from), "17:45");
  assert.equal(clockAt(2, from), "17:47");
  assert.equal(clockAt(20, from), "18:05");
});

test("a list of arrivals has a key that changes with what a passenger sees", () => {
  const bus = { bus_id: "TJ-1", route: "2A", eta_min: 3, stops_away: 2, tier: "T1", bus_type: "SB", measured_at_stop: "Tosari", measured_ago_s: 10,
    levels: { bus: "STANDING", women: "STANDING", mixed: "SEATS_AVAILABLE" } };
  const key = boardKey([bus]);
  assert.equal(boardKey([{ ...bus, measured_ago_s: 200 }]), key, "ageing inside the same state is no change");
  assert.notEqual(boardKey([{ ...bus, measured_ago_s: 400 }]), key);
  assert.notEqual(boardKey([{ ...bus, eta_min: 2 }]), key);
  assert.notEqual(boardKey([{ ...bus, stops_away: 1 }]), key);
  assert.notEqual(boardKey([{ ...bus, levels: { ...bus.levels, bus: "FULL" } }]), key);
});

test("an empty list has a key of its own, so a screen that starts with nothing drawn still draws it", () => {
  assert.notEqual(boardKey([]), "");
  assert.notEqual(boardKey([]), boardKey([{ bus_id: "TJ-1", route: "1", eta_min: 1, stops_away: 1, tier: "T1", bus_type: "SB",
    measured_at_stop: "A", measured_ago_s: 0, levels: { bus: "FULL", women: "FULL", mixed: "FULL" } }]));
});
