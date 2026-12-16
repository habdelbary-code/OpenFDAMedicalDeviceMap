// Tests for static/js/art.js (only the part that does not touch the page).
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { test } from "node:test";

import { drawingFor } from "../../static/js/art.js";

test("each named family has a drawing that exists", () => {
  for (const family of ["Drapes", "Gowns", "Laparoscopic instruments", "Suction tubing", "Tourniquets", "Ultrasonic instruments"]) {
    const path = drawingFor(family);
    assert.match(path, /^\/img\/families\/[a-z]+\.svg$/);
    assert.ok(existsSync(new URL(`../../static${path}`, import.meta.url)), path);
  }
});

test("other families have no drawing", () => {
  assert.equal(drawingFor("Family A"), null);
  assert.equal(drawingFor("__proto__"), null);
  assert.equal(drawingFor("toString"), null);
});
