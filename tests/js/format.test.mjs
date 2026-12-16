// Tests for static/js/format.js. Run: node --test tests/js/*.test.mjs
// The codes below are SYNTHETIC test values, not real devices or figures.

import assert from "node:assert/strict";
import { test } from "node:test";

import {
  activeFilterCount,
  DEFAULT_RECORD_QUERY,
  filterCodes,
  formatCount,
  formatDate,
  formatShare,
  groupByFamily,
  isSmallGroup,
  labelKey,
  pageCount,
  parseRoute,
  plural,
  rangeText,
  recordsQuery,
  sortCodes,
  stripLabel,
  stripCells,
  toCells,
  yesNo,
} from "../../static/js/format.js";

const sum = (xs) => xs.reduce((a, b) => a + b, 0);

test("toCells always adds up to the size", () => {
  assert.deepEqual(toCells([1, 1, 1]), [34, 33, 33]);
  assert.deepEqual(toCells([999, 1]), [100, 0]);
  assert.deepEqual(toCells([0, 0]), [0, 0]);
  assert.deepEqual(toCells([0, 5]), [0, 100]);
  assert.deepEqual(toCells([1, 2], 10), [3, 7]);
  for (const counts of [[7, 3], [1, 2, 3, 4], [12345, 678], [1, 1, 1, 1, 1, 1, 1]]) {
    assert.equal(sum(toCells(counts)), 100);
  }
});

test("stripCells never shows a mixed group as all or nothing", () => {
  assert.deepEqual(stripCells(999, 1), [99, 1]);
  assert.deepEqual(stripCells(1, 999), [1, 99]);
  assert.deepEqual(stripCells(5, 0), [100, 0]);
  assert.deepEqual(stripCells(0, 5), [0, 100]);
  assert.deepEqual(stripCells(0, 0), [0, 0]);
  assert.deepEqual(stripCells(70, 30), [70, 30]);
});

test("formatShare edge cases", () => {
  assert.equal(formatShare(0), "0%");
  assert.equal(formatShare(1), "100%");
  assert.equal(formatShare(0.004), "<1%");
  assert.equal(formatShare(0.996), ">99%");
  assert.equal(formatShare(0.995), ">99%");
  assert.equal(formatShare(0.01), "1%");
  assert.equal(formatShare(0.99), "99%");
  assert.equal(formatShare(0.505), "51%");
  assert.equal(formatShare(null), "No data");
  assert.equal(formatShare(undefined), "No data");
});

test("counts and dates use British English", () => {
  assert.equal(formatCount(21414), "21,414");
  assert.equal(plural(1, "record"), "1 record");
  assert.equal(plural(2238, "record"), "2,238 records");
  assert.equal(plural(2, "company", "companies"), "2 companies");
  assert.equal(formatDate("2026-12-01"), "1 December 2026");
  assert.equal(formatDate("2015-05-17", "short"), "17 May 2015");
  assert.equal(formatDate(null), "");
  assert.equal(formatDate("not a date"), "not a date");
});

test("missing values stay not stated", () => {
  assert.equal(yesNo(true), "Yes");
  assert.equal(yesNo(false), "No");
  assert.equal(yesNo(null), "Not stated");
  assert.equal(labelKey(null), "not_stated");
  assert.equal(labelKey(false), "not_labelled");
  assert.equal(labelKey(true), "single_use");
});

const CODES = [
  { code: "BBR", name: "Synthetic beta", family: "Beta", role: "reprocessed", total: 9, single_use_share: null },
  { code: "BBO", name: "Synthetic beta", family: "Beta", role: "original", total: 50, single_use_share: 0.5 },
  { code: "AAO", name: "Synthetic alpha", family: "Alpha", role: "original", total: 20, single_use_share: 0.9 },
  { code: "AAB", name: "Synthetic alpha two", family: "Alpha", role: "original", total: 20, single_use_share: 0.1 },
];

test("groupByFamily orders families, then original before reprocessed", () => {
  const groups = groupByFamily(CODES);
  assert.deepEqual(groups.map((g) => g.family), ["Alpha", "Beta"]);
  assert.deepEqual(groups[0].codes.map((c) => c.code), ["AAB", "AAO"]);
  assert.deepEqual(groups[1].codes.map((c) => c.code), ["BBO", "BBR"]);
});

test("sortCodes keeps codes with no share last", () => {
  assert.deepEqual(sortCodes(CODES, "share-desc").map((c) => c.code), ["AAO", "BBO", "AAB", "BBR"]);
  assert.deepEqual(sortCodes(CODES, "share-asc").map((c) => c.code), ["AAB", "BBO", "AAO", "BBR"]);
  assert.deepEqual(sortCodes(CODES, "records").map((c) => c.code), ["BBO", "AAB", "AAO", "BBR"]);
  assert.deepEqual(sortCodes(CODES, "code").map((c) => c.code), ["AAB", "AAO", "BBO", "BBR"]);
});

test("filterCodes matches code or name, and role", () => {
  assert.deepEqual(filterCodes(CODES, "alpha").map((c) => c.code), ["AAO", "AAB"]);
  assert.deepEqual(filterCodes(CODES, " bbo ").map((c) => c.code), ["BBO"]);
  assert.deepEqual(filterCodes(CODES, "", "reprocessed").map((c) => c.code), ["BBR"]);
  assert.equal(filterCodes(CODES, "zzz").length, 0);
});

test("isSmallGroup uses records with a stated label", () => {
  assert.equal(isSmallGroup({ single_use: 10, not_labelled: 19 }), true);
  assert.equal(isSmallGroup({ single_use: 10, not_labelled: 20 }), false);
  assert.equal(isSmallGroup({ single_use: 0, not_labelled: 0 }), false);
});

test("parseRoute accepts only known views and codes", () => {
  const known = new Set(["FYA"]);
  assert.deepEqual(parseRoute("", known), { view: "overview" });
  assert.deepEqual(parseRoute("#overview", known), { view: "overview" });
  assert.deepEqual(parseRoute("#method", known), { view: "method" });
  assert.deepEqual(parseRoute("#FYA", known), { view: "code", code: "FYA" });
  assert.equal(parseRoute("#ZZZ", known), null);
  assert.equal(parseRoute("#fya", known), null);
  assert.equal(parseRoute("#<script>", known), null);
  assert.equal(parseRoute("#main", known), null);
});

test("recordsQuery leaves out empty filters", () => {
  assert.equal(recordsQuery(DEFAULT_RECORD_QUERY), "sort=brand&order=asc&page=1&per_page=25");
  const state = { ...DEFAULT_RECORD_QUERY, q: "  a&b ", label: "not_stated", kit: "true", page: 3 };
  assert.equal(
    recordsQuery(state),
    "q=a%26b&label=not_stated&kit=true&sort=brand&order=asc&page=3&per_page=25",
  );
  assert.equal(activeFilterCount(DEFAULT_RECORD_QUERY), 0);
  assert.equal(activeFilterCount(state), 3);
});

test("rangeText and pageCount", () => {
  assert.equal(rangeText(1, 25, 0), "No records match");
  assert.equal(rangeText(1, 25, 1), "Showing 1–1 of 1 record");
  assert.equal(rangeText(2, 25, 2238), "Showing 26–50 of 2,238 records");
  assert.equal(rangeText(90, 25, 2238), "Showing 2,226–2,238 of 2,238 records");
  assert.equal(pageCount(0, 25), 1);
  assert.equal(pageCount(26, 25), 2);
});

test("highlights skip small groups and break ties by code", async () => {
  const { highlights } = await import("../../static/js/format.js");
  const c = (code, single_use, not_labelled, total = single_use + not_labelled) => ({
    code, single_use, not_labelled, total,
    single_use_share: single_use + not_labelled ? single_use / (single_use + not_labelled) : null,
  });
  const codes = [c("BBB", 50, 50), c("AAA", 90, 10), c("TINY", 5, 0), c("ZZZ", 10, 90, 500), c("NIL", 0, 0), c("AAB", 90, 10)];
  const h = highlights(codes);
  assert.equal(h.highest.code, "AAA"); // TINY (100%) is a small group; AAA beats AAB on the tie
  assert.equal(h.lowest.code, "ZZZ");
  assert.equal(h.largest.code, "ZZZ");
  assert.deepEqual(highlights([]), { highest: null, lowest: null, largest: null });
});

test("strip label counts records, not products, because a share is over records", () => {
  assert.equal(stripLabel(40, 60), "About 40 in every 100 records declared single-use");
  assert.doesNotMatch(stripLabel(1, 1), /products/);
});
