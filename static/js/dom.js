// Small helpers for building the page. Text always goes in through textContent, so a brand
// or company name containing markup is shown as text and never runs.

const SVG_NS = "http://www.w3.org/2000/svg";

/**
 * el("p", { class: "note", text: "Hello" }, child, ...). Attributes are set one by one;
 * `text` becomes textContent; `on` maps event names to handlers.
 */
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  return assemble(node, props, children);
}

export function svg(tag, props = {}, ...children) {
  const node = document.createElementNS(SVG_NS, tag);
  return assemble(node, props, children);
}

function assemble(node, props, children) {
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "text") node.textContent = String(value);
    else if (key === "on") for (const [event, fn] of Object.entries(value)) node.addEventListener(event, fn);
    else node.setAttribute(key, value === true ? "" : String(value));
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

/** A 20 px line icon from a list of SVG path strings. Decorative: hidden from readers. */
export function icon(paths, extraClass = "") {
  return svg(
    "svg",
    { class: `icon ${extraClass}`.trim(), viewBox: "0 0 20 20", width: 20, height: 20, "aria-hidden": "true", focusable: "false" },
    paths.map((d) => svg("path", { d, fill: "none", stroke: "currentColor", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round" })),
  );
}

export const ICONS = {
  search: ["M8.5 3.5a5 5 0 1 1 0 10 5 5 0 0 1 0-10Z", "m12.2 12.2 4.3 4.3"],
  external: ["M11 4h5v5", "M16 4l-7 7", "M14 11.5V16H4V6h4.5"],
  chevron: ["m6 8 4 4 4-4"],
  close: ["m5 5 10 10", "M15 5 5 15"],
  link: ["M8.5 11.5a3 3 0 0 0 4.2 0l2.8-2.8a3 3 0 0 0-4.2-4.2l-.9.9", "M11.5 8.5a3 3 0 0 0-4.2 0l-2.8 2.8a3 3 0 0 0 4.2 4.2l.9-.9"],
  check: ["m4.5 10.5 3.5 3.5 7.5-8"],
  alert: ["M10 3.5 17.5 16h-15L10 3.5Z", "M10 8.5v3.2", "M10 13.8v.1"],
  arrowUp: ["M10 15V5", "m5.5 9.5 4.5-4.5 4.5 4.5"],
  arrowDown: ["M10 5v10", "m5.5 10.5 4.5 4.5 4.5-4.5"],
  sort: ["m6.5 8 3.5-3.5L13.5 8", "m6.5 12 3.5 3.5 3.5-3.5"],
  reset: ["M4 10a6 6 0 1 0 1.8-4.3", "M4 4v3.5h3.5"],
};

let announceTimer;
/** Say something once through the page's single polite live region. */
export function announce(message) {
  const region = document.getElementById("announcer");
  if (!region) return;
  region.textContent = "";
  clearTimeout(announceTimer);
  // A short pause lets screen readers notice the same message said twice.
  announceTimer = setTimeout(() => {
    region.textContent = message;
  }, 60);
}

/** An error box with a retry button that keeps its own focus target. */
export function errorBox(message, onRetry) {
  return el(
    "div",
    { class: "notice notice--error" },
    icon(ICONS.alert, "notice__icon"),
    el(
      "div",
      { class: "notice__body" },
      el("p", { class: "notice__text", text: message }),
      onRetry ? el("button", { class: "button button--secondary", type: "button", text: "Try again", on: { click: onRetry } }) : null,
    ),
  );
}
