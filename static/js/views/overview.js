// Overview: every device type with its strip, which visitors can filter and sort.

import { announce, el, icon, ICONS } from "../dom.js";
import {
  filterCodes,
  formatDate,
  formatShare,
  groupByFamily,
  isSmallGroup,
  plural,
  roleWord,
  SMALL_GROUP,
  sortCodes,
} from "../format.js";
import { renderStrip, swatch } from "../strip.js";

const SORTS = [
  ["family", "Grouped by family"],
  ["share-desc", "Single-use share, highest first"],
  ["share-asc", "Single-use share, lowest first"],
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
  const families = new Set(codes.map((c) => c.family)).size;

  const list = el("div", { class: "rows-holder" });
  const count = el("p", { class: "toolbar__count", id: "overview-count" });

  function draw() {
    const shown = sortCodes(filterCodes(codes, settings.text, settings.role), settings.sort);
    count.textContent = `Showing ${shown.length} of ${plural(codes.length, "device type")}`;
    if (shown.length === 0) {
      list.replaceChildren(
        el(
          "div",
          { class: "empty" },
          el("p", { text: "No device type matches these filters." }),
          el("button", { class: "button button--secondary", type: "button", text: "Clear filters", on: { click: clear } }),
        ),
      );
      return;
    }
    if (settings.sort === "family") {
      list.replaceChildren(
        ...groupByFamily(shown).map(({ family, codes: members }) =>
          el(
            "section",
            { class: "family", "aria-label": family },
            el("h2", { class: "family__name", text: family }),
            el("ul", { class: "rows" }, members.map((c) => row(c, { showFamily: false }))),
          ),
        ),
      );
    } else {
      list.replaceChildren(el("ul", { class: "rows rows--flat" }, shown.map((c) => row(c, { showFamily: true }))));
    }
  }

  const search = el("input", {
    class: "input",
    type: "search",
    id: "overview-search",
    autocomplete: "off",
    value: settings.text,
    "aria-describedby": "overview-count",
  });
  search.addEventListener("input", () => {
    settings.text = search.value;
    draw();
    announce(count.textContent);
  });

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

  function clear() {
    settings.text = "";
    settings.role = "all";
    search.value = "";
    roleButtons.forEach((b, i) => b.setAttribute("aria-pressed", String(i === 0)));
    draw();
    announce(count.textContent);
    search.focus();
  }

  const asOf = ctx.data.data_as_of ? formatDate(ctx.data.data_as_of) : "an unknown date";

  view.replaceChildren(
    el(
      "header",
      { class: "page-head" },
      el("h1", { tabindex: "-1", text: "Which medical devices are made to be used once?" }),
      el(
        "p",
        { class: "lede" },
        "For each FDA device type, the share of records on the US market that their makers declare single-use. Open a device type to see its companies, brands and individual records.",
      ),
      el("p", { class: "page-head__meta", text: `${plural(codes.length, "device type")} in ${plural(families, "family", "families")}. openFDA release of ${asOf}. Figures for different device types must not be added together: one device can belong to several.` }),
    ),
    el(
      "div",
      { class: "toolbar", role: "group", "aria-label": "Filter and sort device types" },
      el(
        "div",
        { class: "field field--grow" },
        el("label", { class: "field__label", for: "overview-search", text: "Find a device type" }),
        el("div", { class: "input-icon" }, icon(ICONS.search), search),
      ),
      el(
        "div",
        { class: "field" },
        el("span", { class: "field__label", id: "role-label", text: "Role" }),
        el("div", { class: "segmented", role: "group", "aria-labelledby": "role-label" }, roleButtons),
      ),
      el("div", { class: "field" }, el("label", { class: "field__label", for: "overview-sort", text: "Order" }), sort),
    ),
    el("div", { class: "results-bar" }, count, legend()),
    list,
  );
  draw();
}
