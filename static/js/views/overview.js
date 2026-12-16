// Overview: every device type with its strip, which visitors can filter and sort.

import { drawing } from "../art.js";
import { renderCompare } from "../compare.js";
import { announce, el, icon, ICONS } from "../dom.js";
import {
  filterCodes,
  formatCount,
  formatDate,
  formatShare,
  groupByFamily,
  highlights,
  isSmallGroup,
  plural,
  roleWord,
  SMALL_GROUP,
  sortCodes,
} from "../format.js";
import { renderStrip, swatch } from "../strip.js";

const SORTS = [
  ["family", "By family"],
  ["share-desc", "Highest share first"],
  ["share-asc", "Lowest share first"],
  ["records", "Most records first"],
];
const ROLES = [
  ["all", "All"],
  ["original", "Original"],
  ["reprocessed", "Reprocessed"],
];

export function legend() {
  return el(
    "ul",
    { class: "legend", "aria-label": "Key" },
    el("li", {}, swatch("single"), "Single-use"),
    el("li", {}, swatch("other"), "Not labelled single-use"),
  );
}

/** One device type as a row. The code link covers the whole row. */
function row(c, { showFamily }) {
  const stated = c.single_use + c.not_labelled;
  const flags = el("ul", { class: "flags", "aria-label": "Notes" });
  if (isSmallGroup(c)) {
    flags.append(el("li", { class: "flag flag--caution", text: `Small group: under ${SMALL_GROUP} records` }));
  }
  if (c.not_stated > 0) flags.append(el("li", { class: "flag", text: `${plural(c.not_stated, "record")} not stated` }));
  if (c.kits > 0) flags.append(el("li", { class: "flag", text: plural(c.kits, "kit") }));

  const strip = el("div", { class: "row__strip" });
  if (stated > 0) renderStrip(strip, c.single_use, c.not_labelled);
  else strip.append(el("p", { class: "row__empty", text: "No products currently listed" }));

  return el(
    "li",
    { class: "row" },
    el(
      "div",
      { class: "row__id" },
      el("a", { class: "row__link", href: `#${c.code}` }, el("span", { class: "row__code", text: c.code }), el("span", { class: "visually-hidden", text: `, ${c.name}` })),
      el("p", { class: "row__name", text: c.name }),
      el("p", { class: "row__meta" }, el("span", { class: `role role--${c.role}`, text: roleWord(c.role) }), showFamily ? el("span", { class: "row__family", text: c.family }) : null),
    ),
    strip,
    el(
      "div",
      { class: "row__figure" },
      el("p", { class: "row__pct", text: stated > 0 ? formatShare(c.single_use_share) : "–" }),
      el("p", { class: "row__pct-label", text: stated > 0 ? "single-use" : "no records" }),
    ),
    el(
      "div",
      { class: "row__counts" },
      el("p", { text: plural(c.total, "record") }),
      el("p", { text: plural(c.companies, "company", "companies") }),
    ),
    flags.childElementCount ? flags : null,
  );
}

export function renderOverview(view, ctx) {
  const settings = ctx.overview;
  const codes = ctx.data.product_codes;
  const families = groupByFamily(codes).map((g) => g.family);
  const asOf = ctx.data.data_as_of ? formatDate(ctx.data.data_as_of) : "an unknown date";

  // --- Chart with its two controls ---------------------------------------------------
  const compareBody = el("div", { class: "compare__body" });
  const count = el("p", { class: "visually-hidden", id: "overview-count" });

  const roleButtons = ROLES.map(([value, text]) =>
    el("button", {
      class: "segmented__button",
      type: "button",
      "data-value": value,
      "aria-pressed": String(settings.role === value),
      text,
      on: {
        click: () => {
          settings.role = value;
          for (const b of roleButtons) b.setAttribute("aria-pressed", String(b.dataset.value === value));
          draw();
          announce(count.textContent);
        },
      },
    }),
  );
  const sort = el(
    "select",
    { class: "select", id: "overview-sort" },
    SORTS.map(([value, text]) => el("option", { value, text, selected: settings.sort === value })),
  );
  sort.addEventListener("change", () => {
    settings.sort = sort.value;
    draw();
    announce(`Sorted: ${sort.selectedOptions[0].textContent}.`);
  });

  const compare = el(
    "section",
    { class: "panel compare", "aria-labelledby": "compare-heading" },
    el(
      "div",
      { class: "compare__head" },
      el(
        "div",
        { class: "panel__head" },
        el("h2", { class: "panel__title", id: "compare-heading", text: "Single-use share by device type" }),
        el(
          "ul",
          { class: "legend", "aria-label": "Key" },
          el("li", {}, el("span", { class: "key key--single", "aria-hidden": "true" }), "Declared single-use"),
          el("li", {}, el("span", { class: "key key--other", "aria-hidden": "true" }), "Not labelled single-use"),
        ),
      ),
      el(
        "div",
        { class: "toolbar toolbar--compact", role: "group", "aria-label": "Order and filter the chart" },
        el(
          "div",
          { class: "field" },
          el("span", { class: "field__label", id: "role-label", text: "Show" }),
          el("div", { class: "segmented", role: "group", "aria-labelledby": "role-label" }, roleButtons),
        ),
        el("div", { class: "field" }, el("label", { class: "field__label", for: "overview-sort", text: "Order" }), sort),
      ),
    ),
    count,
    compareBody,
    el("p", { class: "panel__note", text: "Figures for different device types must not be added together: one device can belong to several." }),
  );

  // --- Detailed rows, folded away until asked for ---------------------------------------
  const list = el("div", { class: "rows-holder", id: "details-list", hidden: !settings.detailsOpen });
  const detailsToggle = el(
    "button",
    { class: "disclosure", type: "button", "aria-expanded": String(Boolean(settings.detailsOpen)), "aria-controls": "details-list" },
    icon(ICONS.chevron, "disclosure__icon"),
    el("span", { text: "Every device type with its 100-cell strip, record and company counts" }),
  );
  detailsToggle.addEventListener("click", () => {
    settings.detailsOpen = !settings.detailsOpen;
    detailsToggle.setAttribute("aria-expanded", String(settings.detailsOpen));
    list.hidden = !settings.detailsOpen;
  });

  function draw() {
    const shown = sortCodes(filterCodes(codes, "", settings.role), settings.sort);
    count.textContent = `Showing ${shown.length} of ${plural(codes.length, "device type")}`;
    if (shown.length === 0) {
      compareBody.replaceChildren(el("p", { class: "empty", text: "No device type matches this filter." }));
      list.replaceChildren();
      return;
    }
    renderCompare(compareBody, shown, settings.sort === "family");
    if (settings.sort === "family") {
      list.replaceChildren(
        legend(),
        ...groupByFamily(shown).map(({ family, codes: members }) =>
          el(
            "section",
            { class: "family", "aria-label": family },
            el("h3", { class: "family__name" }, drawing(family, 40, "art--small"), el("span", { text: family })),
            el("ul", { class: "rows" }, members.map((c) => row(c, { showFamily: false }))),
          ),
        ),
      );
    } else {
      list.replaceChildren(legend(), el("ul", { class: "rows rows--flat" }, shown.map((c) => row(c, { showFamily: true }))));
    }
  }

  // --- Page ----------------------------------------------------------------------------
  view.replaceChildren(
    el(
      "header",
      { class: "hero" },
      el(
        "div",
        { class: "hero__text" },
        el("h1", { tabindex: "-1", text: "Which medical devices are made to be used once?" }),
        el("p", { class: "hero__lede", text: "For each FDA device type, how many records on the US market their makers declare single-use. A record is one version or model of a product." }),
        el("p", { class: "hero__meta", text: `${plural(codes.length, "device type")} in ${plural(families.length, "family", "families")}. openFDA data of ${asOf}.` }),
      ),
      el(
        "ul",
        { class: "hero__art", "aria-hidden": "true" },
        families.map((f) => {
          const art = drawing(f, 72, "art--hero");
          return art ? el("li", {}, art) : null;
        }),
      ),
    ),
    highlightCards(codes),
    compare,
    el("section", { class: "details", "aria-label": "Device types in detail" }, el("h2", { class: "details__title" }, detailsToggle), list),
  );
  draw();
}

/** Three linked facts, each worked out from the data (see highlights in format.js). */
function highlightCards(codes) {
  const { highest, lowest, largest } = highlights(codes);
  const card = (c, title, value, note, tone) =>
    c
      ? el(
          "li",
          {},
          el(
            "a",
            { class: `fact fact--${tone}`, href: `#${c.code}` },
            el("span", { class: "fact__title", text: title }),
            el("span", { class: "fact__value", text: value }),
            el("span", { class: "fact__note" }, el("strong", { text: c.code }), ` ${c.name}`),
            el("span", { class: "fact__more", text: note }),
          ),
        )
      : null;
  return el(
    "ul",
    { class: "facts-row", "aria-label": "Highlights" },
    card(highest, "Highest single-use share", highest && formatShare(highest.single_use_share), `${plural(highest?.total ?? 0, "record")}`, "single"),
    card(lowest, "Lowest single-use share", lowest && formatShare(lowest.single_use_share), `${plural(lowest?.total ?? 0, "record")}`, "other"),
    card(largest, "Most records", largest && formatCount(largest.total), `${largest ? formatShare(largest.single_use_share) : ""} single-use`, "neutral"),
  );
}
