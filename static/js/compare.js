// Overview chart: every shown device type's single-use share on one 0–100% scale.
// It follows the overview's filters and order. Each row opens its device type.

import { drawingFor } from "./art.js";
import { el, svg } from "./dom.js";
import { formatShare, groupByFamily, isSmallGroup, plural, roleWord } from "./format.js";

const WIDTH = 1000; // viewBox units; the bar stretches to its column
const TICKS = [0.25, 0.5, 0.75];

function bar(c) {
  const stated = c.single_use + c.not_labelled;
  const root = svg("svg", { class: "sbar", viewBox: `0 0 ${WIDTH} 20`, preserveAspectRatio: "none", "aria-hidden": "true", focusable: "false" });
  if (stated === 0) return root;
  const filled = c.single_use_share * WIDTH;
  root.append(
    svg("rect", { class: "sbar__rest", x: 0, y: 2, width: WIDTH, height: 16 }),
    svg("rect", { class: "sbar__single", x: 0, y: 2, width: filled, height: 16 }),
    ...TICKS.map((t) => svg("line", { class: "sbar__tick", x1: t * WIDTH, x2: t * WIDTH, y1: 0, y2: 20 })),
  );
  return root;
}

function summary(c) {
  const stated = c.single_use + c.not_labelled;
  if (stated === 0) return "no products currently listed";
  return `${formatShare(c.single_use_share)} single-use, ${plural(c.total, "record")}, ${plural(c.companies, "company", "companies")}`;
}

function row(c, readout) {
  const stated = c.single_use + c.not_labelled;
  const small = isSmallGroup(c);
  const link = el(
    "a",
    { class: "srow", href: `#${c.code}` },
    el("span", { class: "srow__code", text: c.code }),
    el("span", { class: "srow__name", text: c.name }),
    el("span", { class: "srow__bar" }, bar(c)),
    el("span", { class: "srow__pct", text: stated > 0 ? formatShare(c.single_use_share) : "–" }),
    el("span", { class: `srow__n${small ? " srow__n--small" : ""}`, text: small ? `${c.total} records, small group` : plural(c.total, "record") }),
    el("span", { class: "visually-hidden", text: `. ${roleWord(c.role)}. ${summary(c)}.` }),
  );
  const show = () => {
    readout.replaceChildren(
      el("span", { class: "compare__readout-code", text: `${c.code} ${c.name}` }),
      el("span", { text: `${roleWord(c.role)}. ${summary(c)}.` }),
    );
  };
  link.addEventListener("mouseenter", show);
  link.addEventListener("focus", show);
  return el("li", { class: "compare__item" }, link);
}

/** Draw the chart for `codes` (already filtered and sorted) into `container`. */
export function renderCompare(container, codes, byFamily) {
  const readout = el("p", { class: "compare__readout", "aria-hidden": "true" });
  const hint = () => readout.replaceChildren(el("span", { class: "compare__hint", text: "Point at or tab to a device type for its figures. Choose one to open it." }));
  hint();

  const items = [];
  if (byFamily) {
    for (const { family, codes: members } of groupByFamily(codes)) {
      const src = drawingFor(family);
      items.push(
        el(
          "li",
          { class: "compare__family", "aria-hidden": "true" },
          src ? el("img", { class: "art art--tiny", src, alt: "", width: 24, height: 24 }) : null,
          el("span", { text: family }),
        ),
      );
      items.push(...members.map((c) => row(c, readout)));
    }
  } else items.push(...codes.map((c) => row(c, readout)));

  const list = el("ul", { class: "compare__list" }, items);
  list.addEventListener("mouseleave", hint);

  container.replaceChildren(
    el(
      "div",
      { class: "compare__axis", "aria-hidden": "true" },
      ["0%", "25%", "50%", "75%", "100%"].map((t) => el("span", { text: t })),
    ),
    list,
    readout,
  );
}
