// Draws the strip of 100 cells. Two layouts are built; CSS shows one per screen width.

import { cellsFor } from "./format.js";

const SVG = "http://www.w3.org/2000/svg";
const CELL = 10;
const GAP = 2;
const STROKE = 1.5; // outline of "not labelled" cells, kept inside the cell

const LAYOUTS = [
  { name: "wide", columns: 50, rows: 2 },
  { name: "narrow", columns: 25, rows: 4 },
];

function drawLayout({ name, columns, rows }, filled, label) {
  const width = columns * (CELL + GAP) - GAP;
  const height = rows * (CELL + GAP) - GAP;
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("class", `strip strip--${name}`);
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("width", String(width));
  svg.setAttribute("height", String(height));
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", label);
  svg.setAttribute("focusable", "false");

  // Fill down each column, then across, so the filled part reads like a bar.
  for (let i = 0; i < 100; i += 1) {
    const x = Math.floor(i / rows) * (CELL + GAP);
    const y = (i % rows) * (CELL + GAP);
    const rect = document.createElementNS(SVG, "rect");
    if (i < filled) {
      rect.setAttribute("class", "cell cell--single");
      rect.setAttribute("x", String(x));
      rect.setAttribute("y", String(y));
      rect.setAttribute("width", String(CELL));
      rect.setAttribute("height", String(CELL));
    } else {
      rect.setAttribute("class", "cell cell--other");
      rect.setAttribute("x", String(x + STROKE / 2));
      rect.setAttribute("y", String(y + STROKE / 2));
      rect.setAttribute("width", String(CELL - STROKE));
      rect.setAttribute("height", String(CELL - STROKE));
    }
    svg.append(rect);
  }
  return svg;
}

/** Replace the contents of `container` with strips for a share between 0 and 1. */
export function renderStrip(container, share) {
  const filled = cellsFor(share);
  container.replaceChildren();
  if (filled === null) return;
  const label = `${filled} of 100 cells marked single-use`;
  for (const layout of LAYOUTS) {
    container.append(drawLayout(layout, filled, label));
  }
}
