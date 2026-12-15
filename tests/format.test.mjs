import assert from "node:assert/strict";
import test from "node:test";

import { agoMinutes, levelState, place, rowKey } from "../web/components/format.js";

test("a reading is fresh for 5 min, stale until 15 min, then gone", () => {
  assert.equal(levelState(0), "fresh");
  assert.equal(levelState(300), "fresh");
  assert.equal(levelState(301), "stale");
  assert.equal(levelState(900), "stale");
  assert.equal(levelState(901), "nodata");
});

test("minutes ago never reads 0", () => {
  assert.equal(agoMinutes(10), 1);
  assert.equal(agoMinutes(89), 1);
  assert.equal(agoMinutes(91), 2);
});

test("the direction loses the English word the API adds", () => {
  assert.equal(place("Toward Kali Besar Barat"), "Kali Besar Barat");
  assert.equal(place("Kota"), "Kota");
});

test("a row is redrawn only when something it shows changes", () => {
  const bus = { bus_id: "1-R07-004", route: "1", eta_min: 3, stops_away: 2, measured_at_stop: "Karet",
    measured_ago_s: 70, levels: { women: "STANDING", mixed: "CROWDED" }, doors: "" };
  assert.equal(rowKey(bus), rowKey({ ...bus, measured_ago_s: 80 }));
  assert.notEqual(rowKey(bus), rowKey({ ...bus, measured_ago_s: 100 }));
  assert.notEqual(rowKey(bus), rowKey({ ...bus, levels: { women: "FULL", mixed: "CROWDED" } }));
  assert.notEqual(rowKey(bus), rowKey({ ...bus, measured_ago_s: 400 }));
});
