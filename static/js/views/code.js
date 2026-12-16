// One device type (#FYA): headline share, figure tiles that filter the records, the
// family's other codes, brands not labelled single-use, companies and the records.

import { getExamples } from "../api.js";
import { drawing } from "../art.js";
import { createCompanies } from "../companies.js";
import { announce, el, errorBox, icon, ICONS } from "../dom.js";
import { formatCount, formatShare, isSmallGroup, plural, roleWord, SMALL_GROUP } from "../format.js";
import { createRecords } from "../records.js";
import { renderStrip } from "../strip.js";
import { legend } from "./overview.js";

const EXAMPLE_LIMIT = 50;

function prefersReducedMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function headline(c) {
  const stated = c.single_use + c.not_labelled;
  const box = el("section", { class: "panel headline", "aria-labelledby": "headline-heading" });
  box.append(el("h2", { class: "visually-hidden", id: "headline-heading", text: "Single-use share" }));
  if (stated === 0) {
    box.append(el("p", { class: "headline__empty", text: c.total === 0 ? "No products currently listed under this code." : "No record under this code states whether it is single-use." }));
    return box;
  }
  const strip = el("div", { class: "headline__strip" });
  renderStrip(strip, c.single_use, c.not_labelled);
  const basis = c.not_stated > 0 ? "records with a stated label" : "records on the market";
  box.append(
    el(
      "div",
      { class: "headline__figure" },
      el("p", { class: "headline__pct", text: formatShare(c.single_use_share) }),
      el("p", { class: "headline__text", text: `${formatCount(c.single_use)} of ${formatCount(stated)} ${basis} are declared single-use.` }),
    ),
    el("div", { class: "headline__chart" }, strip, legend()),
  );
  if (isSmallGroup(c)) {
    box.append(
      el(
        "p",
        { class: "notice notice--caution" },
        icon(ICONS.alert, "notice__icon"),
        el("span", { text: `Small group: fewer than ${SMALL_GROUP} records state a label, so one record moves the share by several points.` }),
      ),
    );
  }
  return box;
}

/** Tiles that double as filters for the records table. */
function tiles(c, records) {
  const defs = [
    { key: "all", title: "On the market", value: c.total, note: "records", filter: { label: "", kit: "" } },
    { key: "single_use", title: "Single-use", value: c.single_use, note: "records", filter: { label: "single_use", kit: "" }, swatch: "single" },
    { key: "not_labelled", title: "Not labelled single-use", value: c.not_labelled, note: `from ${plural(c.companies_not_labelled, "company", "companies")}`, filter: { label: "not_labelled", kit: "" }, swatch: "other" },
    { key: "not_stated", title: "Not stated", value: c.not_stated, note: "records with no label", filter: { label: "not_stated", kit: "" } },
    { key: "kits", title: "Kits", value: c.kits, note: "included in the share", filter: { label: "", kit: "true" } },
  ];
  const buttons = [];
  const list = el(
    "ul",
    { class: "tiles", "aria-label": "Figures. Choose one to filter the records." },
    defs.map((d) => {
      const body = [
        el("span", { class: "tile__title", text: d.title }),
        el("span", { class: "tile__value", text: formatCount(d.value) }),
        el("span", { class: "tile__note", text: d.note }),
      ];
      // A tile with nothing to show filters to an empty table, so it is not a control.
      if (d.value === 0 && d.key !== "all") return el("li", {}, el("div", { class: "tile tile--static" }, body));
      const button = el("button", { class: `tile tile--${d.key}`, type: "button", "aria-pressed": "false", "aria-describedby": "tiles-hint" }, body);
      button.addEventListener("click", () => {
        records.set({ ...d.filter, company: "" });
        announce(d.key === "all" ? "Showing all records." : `Showing records: ${d.title}.`);
        document.getElementById("records")?.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" });
      });
      buttons.push([button, d]);
      return el("li", {}, button);
    }),
  );
  const sync = (s) => {
    for (const [button, d] of buttons) {
      const match = s.label === d.filter.label && s.kit === d.filter.kit && !s.company && !s.q.trim() && !s.published_from && !s.published_to;
      button.setAttribute("aria-pressed", String(match));
    }
  };
  records.onChange(sync);
  sync(records.state);
  return el("div", { class: "tiles-wrap" }, list, el("p", { class: "tiles__hint", id: "tiles-hint", text: "Choose a figure to list those records." }));
}

function family(c, ctx) {
  const others = ctx.data.product_codes.filter((o) => o.family === c.family && o.code !== c.code);
  if (others.length === 0) return null;
  const hasReprocessed = c.role === "reprocessed" || others.some((o) => o.role === "reprocessed");
  return el(
    "section",
    { class: "panel family-note", "aria-labelledby": "family-heading" },
    el("h2", { class: "panel__title", id: "family-heading", text: `Also in ${c.family}` }),
    hasReprocessed
      ? el("p", { class: "panel__sub", text: "A reprocessed device is a single-use device that has been processed for another use. Reprocessed devices have their own product codes." })
      : null,
    el(
      "ul",
      { class: "family-links" },
      others.map((o) =>
        el(
          "li",
          {},
          el(
            "a",
            { class: "family-link", href: `#${o.code}` },
            el("span", { class: "family-link__code", text: o.code }),
            el("span", { class: "family-link__name", text: o.name }),
            el("span", { class: `role role--${o.role}`, text: roleWord(o.role) }),
            el("span", { class: "family-link__pct", text: o.single_use + o.not_labelled > 0 ? `${formatShare(o.single_use_share)} single-use` : "No products listed" }),
          ),
        ),
      ),
    ),
  );
}

/** Brands not labelled single-use, loaded on first opening and then kept (Step 13). */
function brands(c, ctx) {
  const contentId = "brands-content";
  const toggle = el("button", { class: "disclosure", type: "button", "aria-expanded": "false", "aria-controls": contentId }, icon(ICONS.chevron, "disclosure__icon"), el("span", { text: "Brands not labelled single-use" }));
  const content = el("div", { class: "brands__content", id: contentId, hidden: true });
  let controller = null;

  function draw(body) {
    const parts = [
      el("p", { class: "brands__summary", text: `${formatCount(c.not_labelled)} of ${formatCount(c.total)} records are not labelled single-use, from ${plural(c.companies_not_labelled, "company", "companies")}.` }),
    ];
    if (body.items.length === 0) {
      parts.push(
        el("p", {
          text: c.not_stated === 0 ? "Every product listed under this code is declared single-use." : `No product under this code is marked as not single-use, but ${plural(c.not_stated, "record")} do not state either way.`,
        }),
      );
    } else {
      parts.push(
        el(
          "div",
          { class: "table-holder" },
          el(
            "table",
            { class: "table table--brands" },
            el("caption", { class: "visually-hidden", text: `Brands of ${c.code} not labelled single-use, one row per brand and company` }),
            el("thead", {}, el("tr", {}, el("th", { scope: "col", text: "Brand" }), el("th", { scope: "col", text: "Company" }), el("th", { scope: "col", class: "num", text: "Versions" }), el("th", { scope: "col", text: "FDA record" }))),
            el(
              "tbody",
              {},
              body.items.map((item) => {
                const brand = item.brand_name || "No brand name";
                return el(
                  "tr",
                  {},
                  el("td", { "data-label": "Brand", text: brand }),
                  el("td", { "data-label": "Company", text: item.company_name || "Not stated" }),
                  el("td", { class: "num", "data-label": "Versions", text: formatCount(item.records) }),
                  el("td", { "data-label": "FDA record" }, el("a", { href: item.accessgudid_url, rel: "noopener noreferrer", "aria-label": `View FDA record for ${brand}` }, "View FDA record", icon(ICONS.external))),
                );
              }),
            ),
          ),
        ),
      );
      if (body.total_groups > body.items.length) {
        parts.push(el("p", { class: "panel__note", text: `Showing ${formatCount(body.items.length)} of ${formatCount(body.total_groups)} brands. Use the records table below to search them all.` }));
      }
    }
    parts.push(el("p", { class: "notice notice--info", text: "Not labelled single-use does not mean proven reusable. Check the manufacturer’s instructions." }));
    content.replaceChildren(...parts);
  }

  async function load() {
    if (ctx.examples.has(c.code)) {
      draw(ctx.examples.get(c.code));
      return;
    }
    controller = new AbortController();
    content.replaceChildren(el("p", { class: "loading", text: "Loading brands…" }));
    content.setAttribute("aria-busy", "true");
    try {
      const body = await getExamples(c.code, EXAMPLE_LIMIT, controller.signal);
      ctx.examples.set(c.code, body);
      draw(body);
    } catch (error) {
      if (controller.signal.aborted) return;
      content.replaceChildren(errorBox(error.message, load));
      announce(`Brands could not be loaded. ${error.message}`);
    } finally {
      content.removeAttribute("aria-busy");
    }
  }

  toggle.addEventListener("click", () => {
    const open = toggle.getAttribute("aria-expanded") === "true";
    toggle.setAttribute("aria-expanded", String(!open));
    content.hidden = open;
    if (!open) load();
  });

  return {
    element: el("section", { class: "panel brands", "aria-label": "Brands not labelled single-use" }, el("h2", { class: "panel__title panel__title--disclosure" }, toggle), content),
    destroy: () => controller?.abort(),
  };
}

export function renderCode(view, ctx, route) {
  const c = ctx.byCode.get(route.code);
  const records = createRecords(c.code);
  const companies = createCompanies(c.code, records);
  const brandPanel = brands(c, ctx);

  const copied = el("span", { class: "copy-status", role: "status" });
  const copy = el("button", { class: "button button--secondary", type: "button" }, icon(ICONS.link), "Copy link");
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(location.href);
      copied.className = "copy-status copy-status--ok";
      copied.replaceChildren(icon(ICONS.check), "Link copied");
    } catch {
      copied.className = "copy-status copy-status--error";
      copied.textContent = "Could not copy. Copy the address from the browser bar.";
    }
  });

  view.replaceChildren(
    el(
      "header",
      { class: "page-head page-head--code" },
      drawing(c.family, 88, "art--head"),
      el(
        "div",
        { class: "page-head__title" },
        el("h1", { tabindex: "-1" }, el("span", { class: "code-badge", text: c.code }), el("span", { class: "page-head__name", text: c.name })),
        el("p", { class: "page-head__meta" }, el("span", { class: `role role--${c.role}`, text: roleWord(c.role) }), el("span", { text: c.family }), el("span", { text: plural(c.companies, "company", "companies") })),
      ),
      el("div", { class: "page-head__actions" }, copy, copied),
    ),
    headline(c),
    tiles(c, records),
    family(c, ctx),
    el("div", { class: "split" }, companies.element, brandPanel.element),
    records.element,
  );

  return () => {
    records.destroy();
    companies.destroy();
    brandPanel.destroy();
  };
}
