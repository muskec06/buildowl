import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const listing = JSON.parse(readFileSync(new URL("../store/listing.json", import.meta.url), "utf8"));

test("store texts exist in both languages within the store limits", () => {
  assert.deepEqual(Object.keys(listing).sort(), ["en", "tr"]);
  for (const [locale, t] of Object.entries(listing)) {
    assert.ok(t.title.length <= 30, `${locale} title`);
    assert.ok(t.short.length <= 80, `${locale} short`);
    assert.ok(t.full.length <= 4000, `${locale} full`);
    assert.ok(t.keywords.length <= 100, `${locale} keywords`);
  }
});
