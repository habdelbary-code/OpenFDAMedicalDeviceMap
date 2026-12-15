// Records explorer for one device type: search, filters, sortable columns, pages and a
// detail row for each record. Every figure comes from /api/product-codes/{code}/records.

import { getRecords } from "./api.js";
import { announce, el, errorBox, icon, ICONS } from "./dom.js";
import {
  activeFilterCount,
  DEFAULT_RECORD_QUERY,
  formatCount,
  formatDate,
  LABELS,
  labelKey,
  pageCount,
  rangeText,
  yesNo,
} from "./format.js";
import { swatch } from "./strip.js";

const COLUMNS = [
  { key: "brand", text: "Brand", sortable: true },
  { key: "company", text: "Company", sortable: true },
  { key: "model", text: "Version or model", sortable: true },
  { key: "label", text: "Label" },
  { key: "kit", text: "Kit" },
  { key: "published", text: "Published", sortable: true },
  { key: "more", text: "Details" },
];
const SORT_NAMES = { brand: "brand", company: "company", model: "version or model", published: "publish date" };
const SEARCH_DELAY_MS = 300;

function labelCell(value) {
  const key = labelKey(value);
  const shape = { single_use: "single", not_labelled: "other", not_stated: "unstated" }[key];
  return el("span", { class: `label label--${key}` }, swatch(shape), LABELS[key]);
}

/** One field of a record's detail panel. */
function fact(term, value) {
  return el("div", { class: "facts__item" }, el("dt", { text: term }), el("dd", {}, value));
}

export function createRecords(code) {
  const state = { ...DEFAULT_RECORD_QUERY };
  let controller = null;
  let searchTimer = null;
  let lastTotal = null;
  const listeners = new Set();

  // --- Controls ---------------------------------------------------------------------

  const id = (name) => `records-${name}`;
  const search = el("input", { class: "input", type: "search", id: id("q"), autocomplete: "off", maxlength: 100, placeholder: "Brand, company, model or DI" });
  const label = el(
    "select",
    { class: "select", id: id("label") },
    el("option", { value: "", text: "Any label" }),
    Object.entries(LABELS).map(([value, text]) => el("option", { value, text })),
  );
  const kit = el(
    "select",
    { class: "select", id: id("kit") },
    el("option", { value: "", text: "Kits and non-kits" }),
    el("option", { value: "true", text: "Kits only" }),
    el("option", { value: "false", text: "Exclude kits" }),
  );
  const from = el("input", { class: "input input--date", type: "date", id: id("from") });
  const to = el("input", { class: "input input--date", type: "date", id: id("to") });
  const clearButton = el("button", { class: "button button--ghost", type: "button" }, icon(ICONS.reset), "Clear filters");
  const perPage = el(
    "select",
    { class: "select select--small", id: id("per-page") },
    [25, 50, 100].map((n) => el("option", { value: String(n), text: String(n) })),
  );
  const chips = el("ul", { class: "chips", "aria-label": "Active filters" });
  const range = el("p", { class: "records__range", id: id("range") });
  const status = el("p", { class: "records__status" });
  const tableHolder = el("div", { class: "table-holder" });
  const pager = el("nav", { class: "pager", "aria-label": "Record pages" });

  const field = (forId, text, control, extra = "") =>
    el("div", { class: `field ${extra}`.trim() }, el("label", { class: "field__label", for: forId, text }), control);

  const element = el(
    "section",
    { class: "panel records", id: "records", "aria-labelledby": id("heading") },
    el(
      "div",
      { class: "panel__head" },
      el("h2", { class: "panel__title", id: id("heading"), tabindex: "-1", text: "Records" }),
      el("p", { class: "panel__sub", text: `Every ${code} record on the US market. Each is one version or model, so one product can appear many times.` }),
    ),
    el(
      "div",
      { class: "toolbar toolbar--records", role: "group", "aria-label": "Filter records" },
      field(id("q"), "Search", el("div", { class: "input-icon" }, icon(ICONS.search), search), "field--grow"),
      field(id("label"), "Label", label),
      field(id("kit"), "Kits", kit),
      el(
        "fieldset",
        { class: "field field--dates" },
        el("legend", { class: "field__label", text: "Published to GUDID between" }),
        el("div", { class: "dates" }, el("label", { class: "visually-hidden", for: id("from"), text: "From" }), from, el("span", { class: "dates__sep", "aria-hidden": "true", text: "and" }), el("label", { class: "visually-hidden", for: id("to"), text: "To" }), to),
      ),
      el("div", { class: "field field--end" }, clearButton),
    ),
    chips,
    el("div", { class: "records__bar" }, range, status, el("div", { class: "field field--inline" }, el("label", { class: "field__label", for: id("per-page"), text: "Per page" }), perPage)),
    tableHolder,
    pager,
  );

  // --- Applying changes -------------------------------------------------------------

  function syncControls() {
    if (document.activeElement !== search) search.value = state.q;
    label.value = state.label;
    kit.value = state.kit;
    from.value = state.published_from;
    to.value = state.published_to;
    perPage.value = String(state.per_page);
    clearButton.disabled = activeFilterCount(state) === 0;
    drawChips();
  }

  function drawChips() {
    const items = [];
    const chip = (text, onRemove) =>
      el("li", { class: "chip" }, el("span", { text }), el("button", { class: "chip__remove", type: "button", "aria-label": `Remove filter: ${text}`, on: { click: onRemove } }, icon(ICONS.close)));
    if (state.company) items.push(chip(`Company: ${state.company}`, () => set({ company: "" })));
    if (state.label) items.push(chip(`Label: ${LABELS[state.label]}`, () => set({ label: "" })));
    if (state.kit) items.push(chip(state.kit === "true" ? "Kits only" : "Excluding kits", () => set({ kit: "" })));
    if (state.q.trim()) items.push(chip(`Search: ${state.q.trim()}`, () => set({ q: "" })));
    if (state.published_from) items.push(chip(`From ${formatDate(state.published_from, "short")}`, () => set({ published_from: "" })));
    if (state.published_to) items.push(chip(`To ${formatDate(state.published_to, "short")}`, () => set({ published_to: "" })));
    chips.replaceChildren(...items);
    chips.hidden = items.length === 0;
  }

  /** Change the query. Any filter change returns to page 1. */
  function set(changes, { keepPage = false } = {}) {
    Object.assign(state, changes);
    if (!keepPage) state.page = 1;
    syncControls();
    for (const fn of listeners) fn(state);
    load();
  }

  search.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => set({ q: search.value }), SEARCH_DELAY_MS);
  });
  search.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      clearTimeout(searchTimer);
      set({ q: search.value });
    }
  });
  label.addEventListener("change", () => set({ label: label.value }));
  kit.addEventListener("change", () => set({ kit: kit.value }));
  from.addEventListener("change", () => set({ published_from: from.validity.valid ? from.value : "" }));
  to.addEventListener("change", () => set({ published_to: to.validity.valid ? to.value : "" }));
  perPage.addEventListener("change", () => set({ per_page: Number(perPage.value) }));
  clearButton.addEventListener("click", () => {
    set({ q: "", label: "", kit: "", company: "", published_from: "", published_to: "" });
    search.value = "";
    search.focus();
  });

  // --- Table ------------------------------------------------------------------------

  function headerCell(column) {
    if (!column.sortable) return el("th", { scope: "col", class: `col-${column.key}`, text: column.text });
    const active = state.sort === column.key;
    const ariaSort = active ? (state.order === "asc" ? "ascending" : "descending") : "none";
    const nextOrder = active && state.order === "asc" ? "desc" : "asc";
    const arrow = active ? (state.order === "asc" ? ICONS.arrowUp : ICONS.arrowDown) : ICONS.sort;
    return el(
      "th",
      { scope: "col", class: `col-${column.key}`, "aria-sort": ariaSort },
      el(
        "button",
        {
          class: `sort${active ? " sort--active" : ""}`,
          type: "button",
          on: { click: () => set({ sort: column.key, order: nextOrder }, { keepPage: false }) },
        },
        column.text,
        icon(arrow, "sort__icon"),
      ),
    );
  }

  function recordRows(item, index) {
    const detailId = `record-${state.page}-${index}`;
    const brand = item.brand_name || "No brand name";
    const toggle = el(
      "button",
      { class: "row-toggle", type: "button", "aria-expanded": "false", "aria-controls": detailId },
      el("span", { class: "visually-hidden", text: `Details for ${brand}, ${item.version_or_model_number || "no version or model"}` }),
      icon(ICONS.chevron, "row-toggle__icon"),
    );
    const main = el(
      "tr",
      { class: "record" },
      el("td", { class: "col-brand", "data-label": "Brand" }, el("span", { class: item.brand_name ? "" : "muted", text: brand })),
      el("td", { class: "col-company", "data-label": "Company", text: item.company_name || "Not stated" }),
      el("td", { class: "col-model", "data-label": "Version or model" }, el("span", { class: item.version_or_model_number ? "" : "muted", text: item.version_or_model_number || "Not stated" })),
      el("td", { class: "col-label", "data-label": "Label" }, labelCell(item.is_single_use)),
      el("td", { class: "col-kit", "data-label": "Kit", text: item.is_kit ? "Kit" : "No" }),
      el("td", { class: "col-published", "data-label": "Published", text: item.publish_date ? formatDate(item.publish_date, "short") : "Not stated" }),
      el("td", { class: "col-more" }, toggle),
    );
    const detail = el(
      "tr",
      { class: "record-detail", id: detailId, hidden: true },
      el(
        "td",
        { colspan: COLUMNS.length },
        el(
          "dl",
          { class: "facts" },
          fact("Device identifier (DI)", el("span", { class: "di", text: item.di })),
          fact("Declared single-use", yesNo(item.is_single_use)),
          fact("Sterile when supplied", yesNo(item.is_sterile)),
          fact("Must be sterilised before use", yesNo(item.is_sterilization_prior_use)),
          fact("Kit", item.is_kit ? "Yes" : "No"),
          fact("Published to GUDID", item.publish_date ? formatDate(item.publish_date) : "Not stated"),
        ),
        el(
          "a",
          { class: "button button--secondary", href: item.accessgudid_url, rel: "noopener noreferrer", "aria-label": `View FDA record for ${brand} (AccessGUDID)` },
          "View FDA record",
          icon(ICONS.external),
        ),
      ),
    );
    toggle.addEventListener("click", () => {
      const open = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!open));
      main.classList.toggle("record--open", !open);
      detail.hidden = open;
    });
    return [main, detail];
  }

  function drawTable(body) {
    const sortName = SORT_NAMES[state.sort];
    const table = el(
      "table",
      { class: "table", id: id("table") },
      el("caption", { class: "visually-hidden", text: `${code} records, sorted by ${sortName}, ${state.order === "asc" ? "ascending" : "descending"}. ${range.textContent}.` }),
      el("thead", {}, el("tr", {}, COLUMNS.map(headerCell))),
      el("tbody", {}, body.items.flatMap(recordRows)),
    );
    tableHolder.replaceChildren(table);
  }

  function drawPager(total) {
    const pages = pageCount(total, state.per_page);
    if (total <= state.per_page) {
      pager.replaceChildren();
      return;
    }
    const go = (page) => () => {
      set({ page }, { keepPage: true });
      document.getElementById(id("heading"))?.scrollIntoView({ block: "start" });
    };
    const button = (text, page, disabled, labelText) =>
      el("button", { class: "button button--secondary pager__button", type: "button", disabled, "aria-label": labelText, text, on: { click: go(page) } });
    pager.replaceChildren(
      button("First", 1, state.page === 1, "First page"),
      button("Previous", state.page - 1, state.page === 1, "Previous page"),
      el("p", { class: "pager__where", text: `Page ${formatCount(state.page)} of ${formatCount(pages)}` }),
      button("Next", state.page + 1, state.page >= pages, "Next page"),
      button("Last", pages, state.page >= pages, "Last page"),
    );
  }

  async function load() {
    controller?.abort();
    controller = new AbortController();
    const mine = controller;
    tableHolder.setAttribute("aria-busy", "true");
    tableHolder.classList.add("is-loading");
    status.textContent = "Loading…";
    let body;
    try {
      body = await getRecords(code, state, mine.signal);
    } catch (error) {
      if (mine.signal.aborted) return;
      tableHolder.classList.remove("is-loading");
      tableHolder.removeAttribute("aria-busy");
      status.textContent = "";
      range.textContent = "";
      tableHolder.replaceChildren(errorBox(error.message, () => load()));
      pager.replaceChildren();
      announce(`Records could not be loaded. ${error.message}`);
      return;
    }
    tableHolder.classList.remove("is-loading");
    tableHolder.removeAttribute("aria-busy");
    status.textContent = "";
    lastTotal = body.total;
    range.textContent = rangeText(state.page, state.per_page, body.total);
    if (body.items.length === 0) {
      const any = activeFilterCount(state) > 0;
      tableHolder.replaceChildren(
        el(
          "div",
          { class: "empty" },
          el("p", { text: any ? "No records match these filters." : `No ${code} records are currently on the market.` }),
          any ? el("button", { class: "button button--secondary", type: "button", text: "Clear filters", on: { click: () => clearButton.click() } }) : null,
        ),
      );
    } else drawTable(body);
    drawPager(body.total);
    announce(`${range.textContent}.`);
  }

  syncControls();
  load();

  return {
    element,
    state,
    get total() {
      return lastTotal;
    },
    set,
    onChange(fn) {
      listeners.add(fn);
    },
    destroy() {
      controller?.abort();
      clearTimeout(searchTimer);
      listeners.clear();
    },
  };
}
