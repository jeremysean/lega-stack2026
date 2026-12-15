import assert from "node:assert/strict";
import test from "node:test";

import { findItem } from "../web/components/search.js";

const items = [
  { value: "G1", label: "Bundaran HI Astra · K-L-M · 1" },
  { value: "G2", label: "Bundaran Senayan · A-B · 6" },
  { value: "G3", label: "Juanda · D-E-F · 2, 3, 8" },
];

test("an exact label is a choice, whatever the case or spacing", () => {
  assert.equal(findItem(items, "Juanda · D-E-F · 2, 3, 8")?.value, "G3");
  assert.equal(findItem(items, "  JUANDA · d-e-f · 2, 3, 8 ")?.value, "G3");
});

test("half a name is not a choice until the passenger presses Enter", () => {
  assert.equal(findItem(items, "bundaran"), null);
  assert.equal(findItem(items, "bundaran", true)?.value, "G1");
  assert.equal(findItem(items, "senayan", true)?.value, "G2");
});

test("a route number finds its stops, and nothing found is null", () => {
  assert.equal(findItem(items, ", 8", true)?.value, "G3");
  assert.equal(findItem(items, "zzz", true), null);
  assert.equal(findItem(items, "   ", true), null);
});
