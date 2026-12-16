// Drawn illustrations of each device family. They show the kind of equipment, not any
// maker's product. A family without a drawing simply shows none.

import { el } from "./dom.js";

const DRAWINGS = {
  Drapes: "drape",
  Gowns: "gown",
  "Laparoscopic instruments": "laparoscopic",
  "Suction tubing": "suction",
  Tourniquets: "tourniquet",
  "Ultrasonic instruments": "ultrasonic",
};

/** Path to a family's drawing, or null if it has none. */
export function drawingFor(family) {
  const name = Object.hasOwn(DRAWINGS, family) ? DRAWINGS[family] : null;
  return name ? `/img/families/${name}.svg` : null;
}

/** The drawing as a decorative image (the family name is always in the text beside it). */
export function drawing(family, size, extraClass = "") {
  const src = drawingFor(family);
  if (!src) return null;
  return el("img", { class: `art ${extraClass}`.trim(), src, alt: "", width: size, height: size, decoding: "async" });
}
