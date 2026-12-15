// Page shell: loads the summary once, draws the sidebar and breadcrumbs, and routes between
// the overview (#overview), one device type (#FYA) and the method page (#method).

import { getProductCodes } from "./api.js";
import { announce, el, errorBox } from "./dom.js";
import { formatDate, groupByFamily, parseRoute, roleWord } from "./format.js";
import { renderCode } from "./views/code.js";
import { renderMethod } from "./views/method.js";
import { renderOverview } from "./views/overview.js";

const view = document.getElementById("view");
const app = document.querySelector(".app");
const menuButton = document.getElementById("menu-button");
const sidebar = document.getElementById("sidebar");
const desktop = window.matchMedia("(min-width: 64rem)");

const ctx = {
  data: null, // the /api/product-codes response
  byCode: new Map(),
  overview: { sort: "family", text: "", role: "all" }, // kept while moving between views
  examples: new Map(), // examples per code, loaded once (Step 13)
};
let route = null;
let cleanup = null;

// --- Mobile menu -------------------------------------------------------------------

function setMenu(open, { returnFocus = false } = {}) {
  app.classList.toggle("app--menu-open", open);
  menuButton.setAttribute("aria-expanded", String(open));
  if (open) sidebar.querySelector("a")?.focus();
  else if (returnFocus) menuButton.focus();
}

menuButton.addEventListener("click", () => {
  setMenu(menuButton.getAttribute("aria-expanded") !== "true");
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && app.classList.contains("app--menu-open")) {
    setMenu(false, { returnFocus: true });
  }
});
sidebar.addEventListener("click", (event) => {
  if (event.target.closest("a") && !desktop.matches) setMenu(false);
});
desktop.addEventListener("change", () => setMenu(false));

// --- Sidebar and breadcrumbs ---------------------------------------------------------

function drawCodeNav() {
  const holder = document.getElementById("codenav");
  const groups = groupByFamily(ctx.data.product_codes);
  holder.replaceChildren(
    ...groups.map(({ family, codes }) =>
      el(
        "div",
        { class: "codenav__family" },
        el("p", { class: "codenav__family-name", text: family }),
        el(
          "ul",
          {},
          codes.map((c) =>
            el(
              "li",
              {},
              el(
                "a",
                { class: "codenav__link", href: `#${c.code}`, "data-code": c.code },
                el("span", { class: "codenav__code", text: c.code }),
                c.role === "reprocessed" ? el("span", { class: "codenav__role", text: roleWord(c.role) }) : null,
              ),
            ),
          ),
        ),
      ),
    ),
  );
}

function markCurrent() {
  for (const link of sidebar.querySelectorAll("[data-route], [data-code]")) {
    const current =
      (route.view === "code" && link.dataset.code === route.code) ||
      (route.view !== "code" && link.dataset.route === route.view);
    if (current) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
}

function drawCrumbs() {
  const list = document.getElementById("crumbs");
  const items = [];
  const here = (text) => el("li", {}, el("span", { "aria-current": "page", text }));
  if (route.view === "overview") items.push(here("Overview"));
  else {
    items.push(el("li", {}, el("a", { href: "#overview", text: "Overview" })));
    if (route.view === "method") items.push(here("Method and limits"));
    else {
      const c = ctx.byCode.get(route.code);
      items.push(el("li", { class: "crumbs__family" }, el("span", { text: c.family })));
      items.push(here(`${c.code} ${c.name}`));
    }
  }
  list.replaceChildren(...items);
}

// --- Routing -----------------------------------------------------------------------

function show(next, { moveFocus }) {
  route = next;
  if (cleanup) cleanup();
  cleanup = null;
  const renderers = { overview: renderOverview, code: renderCode, method: renderMethod };
  cleanup = renderers[route.view](view, ctx, route) || null;
  markCurrent();
  drawCrumbs();
  const title = route.view === "code" ? `${route.code} ${ctx.byCode.get(route.code).name}` : route.view === "method" ? "Method and limits" : null;
  document.title = title ? `${title} | Single-Use Device Map` : "Single-Use Device Map";
  if (moveFocus) {
    window.scrollTo(0, 0);
    view.querySelector("h1")?.focus({ preventScroll: true });
  }
}

window.addEventListener("hashchange", () => {
  if (!ctx.data) return;
  const next = parseRoute(location.hash, ctx.byCode);
  // Unknown addresses (including the skip link's #main) leave the current view alone.
  if (next) show(next, { moveFocus: true });
});

// --- Start ---------------------------------------------------------------------------

async function start() {
  view.replaceChildren(el("p", { class: "loading", text: "Loading figures…" }));
  announce("Loading figures.");
  try {
    ctx.data = await getProductCodes();
  } catch (error) {
    const message = error.message || "The figures could not be loaded.";
    view.replaceChildren(errorBox(message, start));
    document.getElementById("codenav").replaceChildren(el("p", { class: "codenav__status", text: "Not loaded." }));
    announce(`${message} Use Try again to reload.`);
    return;
  }
  ctx.byCode = new Map(ctx.data.product_codes.map((c) => [c.code, c]));
  const asOf = ctx.data.data_as_of ? formatDate(ctx.data.data_as_of) : "date unknown";
  document.getElementById("asof").textContent = `Data as of ${asOf}`;
  document.getElementById("footer-asof").textContent = `Data as of ${asOf}.`;
  drawCodeNav();
  const initial = parseRoute(location.hash, ctx.byCode) || { view: "overview" };
  show(initial, { moveFocus: false });
  if (initial.view === "code") window.scrollTo(0, 0);
  announce("Figures loaded.");
}

start();
