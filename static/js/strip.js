// The 100-cell strip: filled cells are single-use, outlined cells are not labelled
// single-use. Two layouts are built; CSS shows one per available width.

import { stripCells, stripLabel } from "./format.js";
import { svg } from "./dom.js";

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
  const root = svg("svg", {
    class: `strip strip--${name}`,
    viewBox: `0 0 ${width} ${height}`,
    width,
    height,
    role: "img",
    "aria-label": label,
    focusable: "false",
  });
  // Fill down each column, then across, so the filled part reads like a bar.
  for (let i = 0; i < 100; i += 1) {
    const x = Math.floor(i / rows) * (CELL + GAP);
    const y = (i % rows) * (CELL + GAP);
    const single = i < filled;
    const inset = single ? 0 : STROKE / 2;
    root.append(
      svg("rect", {
        class: single ? "cell cell--single" : "cell cell--other",
        x: x + inset,
        y: y + inset,
        width: CELL - 2 * inset,
        height: CELL - 2 * inset,
      }),
    );
  }
  return root;
}

/** Replace the contents of `container` with strips for these two counts. */
export function renderStrip(container, singleUse, notLabelled) {
  container.replaceChildren();
  if (singleUse + notLabelled === 0) return;
  const [filled] = stripCells(singleUse, notLabelled);
  const label = stripLabel(singleUse, notLabelled);
  for (const layout of LAYOUTS) container.append(drawLayout(layout, filled, label));
}

/** A small legend swatch matching the strip's cells. */
export function swatch(kind) {
  const inset = kind === "other" ? STROKE / 2 : 0;
  return svg(
    "svg",
    { class: "swatch", viewBox: "0 0 12 12", width: 12, height: 12, "aria-hidden": "true", focusable: "false" },
    svg("rect", {
      class: `cell cell--${kind}`,
      x: inset,
      y: inset,
      width: 12 - 2 * inset,
      height: 12 - 2 * inset,
    }),
  );
}
