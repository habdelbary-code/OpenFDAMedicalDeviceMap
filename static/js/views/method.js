// Method and limits, with a completeness table drawn from the same summary as the overview.

import { el } from "../dom.js";
import { formatCount, formatDate, groupByFamily, roleWord } from "../format.js";

const LIMITS = [
  "These are products registered for sale in the United States. They do not show what the NHS, or any other buyer, purchases or uses.",
  "Each count is a database record for one version or model. A product sold in several sizes can be counted several times.",
  "Companies submit this data themselves. openFDA says it has not been validated and must not be used to make decisions about medical care.",
  "“Not labelled single-use” means only that the maker did not declare the product single-use. It does not show that the product can be reused safely.",
  "One device can belong to several device types, so figures for different types must not be added together.",
  "Only products currently on the US market are counted.",
];

const TERMS = [
  ["Single-use share", "Records declared single-use, divided by records declared single-use plus records not labelled single-use. Records that do not state either way are counted separately and left out of the share."],
  ["Not stated", "The record has no value for single-use. It is never counted as “not labelled single-use”."],
  ["Kit", "A record that bundles several items. Kits are included in the share, and their number is shown beside it."],
  ["Reprocessed", "A single-use device that has been processed for another use. Reprocessed devices have their own product codes."],
  ["Published", "The date the maker published the record to the FDA’s Global Unique Device Identification Database. It is not a date of sale or use."],
];

export function renderMethod(view, ctx) {
  const asOf = ctx.data.data_as_of ? formatDate(ctx.data.data_as_of) : "an unknown date";
  const rows = groupByFamily(ctx.data.product_codes).flatMap((g) => g.codes);

  view.replaceChildren(
    el(
      "header",
      { class: "page-head" },
      el("h1", { tabindex: "-1", text: "Method and limits" }),
      el("p", { class: "lede", text: `How the figures are made, and what they cannot tell you. Data from the openFDA release of ${asOf}.` }),
    ),
    el(
      "div",
      { class: "method-grid" },
      el(
        "section",
        { class: "panel", "aria-labelledby": "limits-heading" },
        el("h2", { class: "panel__title", id: "limits-heading", text: "What these figures can and cannot tell you" }),
        el("ul", { class: "prose-list" }, LIMITS.map((text) => el("li", { text }))),
      ),
      el(
        "section",
        { class: "panel", "aria-labelledby": "terms-heading" },
        el("h2", { class: "panel__title", id: "terms-heading", text: "Terms" }),
        el("dl", { class: "terms" }, TERMS.flatMap(([term, text]) => [el("dt", { text: term }), el("dd", { text })])),
      ),
    ),
    el(
      "section",
      { class: "panel", "aria-labelledby": "source-heading" },
      el("h2", { class: "panel__title", id: "source-heading", text: "Where the data comes from" }),
      el(
        "p",
        { class: "prose" },
        "Records were downloaded from the ",
        el("a", { href: "https://open.fda.gov/apis/device/udi/", text: "openFDA device UDI API" }),
        " for each product code, cleaned, and checked against the API’s own counts before loading. The cleaned counts must equal the API’s exactly. This page reads only the project’s own database and never contacts openFDA.",
      ),
    ),
    el(
      "section",
      { class: "panel", "aria-labelledby": "complete-heading" },
      el("h2", { class: "panel__title", id: "complete-heading", text: "Completeness by device type" }),
      el("p", { class: "panel__sub", text: "Records on the market for each code, and how many leave the single-use field empty. Rows are not added together." }),
      el(
        "div",
        { class: "table-holder" },
        el(
          "table",
          { class: "table table--complete" },
          el("caption", { class: "visually-hidden", text: "Completeness of the single-use field by product code" }),
          el(
            "thead",
            {},
            el(
              "tr",
              {},
              ["Code", "Name", "Role", "Records", "Not stated", "Kits", "Companies"].map((h, i) => el("th", { scope: "col", class: i >= 3 ? "num" : "", text: h })),
            ),
          ),
          el(
            "tbody",
            {},
            rows.map((c) =>
              el(
                "tr",
                {},
                el("th", { scope: "row", "data-label": "Code" }, el("a", { href: `#${c.code}`, text: c.code })),
                el("td", { "data-label": "Name", text: c.name }),
                el("td", { "data-label": "Role", text: roleWord(c.role) }),
                el("td", { class: "num", "data-label": "Records", text: formatCount(c.total) }),
                el("td", { class: c.not_stated > 0 ? "num num--caution" : "num", "data-label": "Not stated", text: formatCount(c.not_stated) }),
                el("td", { class: "num", "data-label": "Kits", text: formatCount(c.kits) }),
                el("td", { class: "num", "data-label": "Companies", text: formatCount(c.companies) }),
              ),
            ),
          ),
        ),
      ),
    ),
  );
}
