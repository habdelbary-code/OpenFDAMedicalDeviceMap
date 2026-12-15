// Companies with the most records for one device type, as stacked bars on one shared
// scale. Hovering or focusing a company fills the readout; choosing it filters the records.

import { getCompanies } from "./api.js";
import { announce, el, errorBox, svg } from "./dom.js";
import { formatCount, formatShare, plural } from "./format.js";
import { swatch } from "./strip.js";

const FEW = 10;
const MORE = 25;
const BAR_WIDTH = 1000; // viewBox units; the bar stretches to its column

function bar(c, max) {
  const scale = (n) => (n / max) * BAR_WIDTH;
  const parts = [
    ["single", c.single_use],
    ["other", c.not_labelled],
    ["unstated", c.not_stated],
  ];
  const root = svg("svg", { class: "cbar", viewBox: `0 0 ${BAR_WIDTH} 16`, preserveAspectRatio: "none", "aria-hidden": "true", focusable: "false" });
  let x = 0;
  for (const [kind, n] of parts) {
    if (n === 0) continue;
    const w = scale(n);
    root.append(svg("rect", { class: `cbar__part cbar__part--${kind}`, x, y: 0, width: w, height: 16 }));
    x += w;
  }
  return root;
}

function describe(c) {
  const stated = c.single_use + c.not_labelled;
  const share = stated > 0 ? `${formatShare(c.single_use / stated)} single-use` : "no stated labels";
  const parts = [`${formatCount(c.single_use)} single-use`, `${formatCount(c.not_labelled)} not labelled single-use`];
  if (c.not_stated > 0) parts.push(`${formatCount(c.not_stated)} not stated`);
  return { headline: `${plural(c.records, "record")}, ${share}`, detail: parts.join(", ") };
}

/** `records` is the records explorer, used to filter by the chosen company. */
export function createCompanies(code, records) {
  let limit = FEW;
  let controller = null;
  let items = [];

  const sub = el("p", { class: "panel__sub" });
  const chart = el("div", { class: "cchart" });
  const readout = el("div", { class: "readout", "aria-hidden": "true" });
  const more = el("button", { class: "button button--ghost", type: "button", hidden: true });

  const element = el(
    "section",
    { class: "panel companies", id: "companies", "aria-labelledby": "companies-heading" },
    el(
      "div",
      { class: "panel__head" },
      el("h2", { class: "panel__title", id: "companies-heading", tabindex: "-1", text: "Companies with the most records" }),
      sub,
    ),
    el(
      "ul",
      { class: "legend", "aria-label": "Key" },
      el("li", {}, swatch("single"), "Single-use"),
      el("li", {}, swatch("other"), "Not labelled single-use"),
      el("li", {}, swatch("unstated"), "Not stated"),
    ),
    el("div", { class: "companies__body" }, chart, readout),
    el("p", { class: "panel__note", text: "Choose a company to list its records below. Bars share one scale: the longest is the company with the most records." }),
    more,
  );

  function showReadout(c) {
    if (!c) {
      readout.replaceChildren(el("p", { class: "readout__hint", text: "Point at or tab to a company to see its figures." }));
      return;
    }
    const { headline, detail } = describe(c);
    readout.replaceChildren(
      el("p", { class: "readout__name", text: c.company_name || "Company not stated" }),
      el("p", { class: "readout__headline", text: headline }),
      el("p", { class: "readout__detail", text: detail }),
    );
  }

  function markChosen() {
    for (const button of chart.querySelectorAll(".crow")) {
      button.setAttribute("aria-pressed", String(button.dataset.company === records.state.company));
    }
  }

  function draw(body) {
    items = body.items;
    const total = body.total_companies;
    sub.textContent = total === 0 ? `No ${code} records are on the market.` : `The ${plural(items.length, "company", "companies")} with the most ${code} records on the market, of ${formatCount(total)} in all.`;
    if (items.length === 0) {
      chart.replaceChildren();
      readout.hidden = true;
      more.hidden = true;
      return;
    }
    const max = items[0].records;
    chart.replaceChildren(
      el(
        "ul",
        { class: "cchart__list" },
        items.map((c) => {
          const name = c.company_name || "Company not stated";
          const { headline, detail } = describe(c);
          const button = el(
            "button",
            {
              class: "crow",
              type: "button",
              "data-company": c.company_name ?? "",
              "aria-pressed": "false",
              disabled: c.company_name ? false : true,
            },
            el("span", { class: "crow__name", text: name }),
            el("span", { class: "crow__bar" }, bar(c, max)),
            el("span", { class: "crow__count", text: formatCount(c.records) }),
            // Read after the visible name and count, so the spoken name starts with what is shown.
            el("span", { class: "visually-hidden", text: ` records. ${headline.replace(/^[^,]*, /, "")}: ${detail}.` }),
          );
          const enter = () => showReadout(c);
          button.addEventListener("mouseenter", enter);
          button.addEventListener("focus", enter);
          button.addEventListener("click", () => {
            const chosen = records.state.company === c.company_name;
            records.set({ company: chosen ? "" : c.company_name });
            announce(chosen ? "Company filter removed." : `Showing records from ${name}.`);
          });
          return el("li", {}, button);
        }),
      ),
    );
    chart.addEventListener("mouseleave", () => showReadout(null));
    readout.hidden = false;
    showReadout(null);
    markChosen();
    more.hidden = total <= FEW;
    more.textContent = limit === FEW ? `Show the top ${Math.min(MORE, total)}` : `Show the top ${FEW}`;
  }

  async function load() {
    controller?.abort();
    controller = new AbortController();
    const mine = controller;
    chart.setAttribute("aria-busy", "true");
    if (!items.length) chart.replaceChildren(el("p", { class: "loading", text: "Loading companies…" }));
    try {
      draw(await getCompanies(code, limit, mine.signal));
    } catch (error) {
      if (mine.signal.aborted) return;
      chart.replaceChildren(errorBox(error.message, load));
      readout.hidden = true;
      announce(`Companies could not be loaded. ${error.message}`);
    } finally {
      if (!mine.signal.aborted) chart.removeAttribute("aria-busy");
    }
  }

  more.addEventListener("click", () => {
    limit = limit === FEW ? MORE : FEW;
    load();
  });
  records.onChange(markChosen);
  load();

  return {
    element,
    destroy() {
      controller?.abort();
    },
  };
}
