// Page behaviour. Step 11 uses the SAMPLE rows in index.html; Step 12 loads real data.

import { renderStrip } from "./strip.js";

function setUpRow(row) {
  const share = Number.parseFloat(row.dataset.share);
  const strip = row.querySelector("[data-strip]");
  if (strip) renderStrip(strip, Number.isNaN(share) ? null : share);

  const button = row.querySelector(".row__toggle");
  const panel = button && document.getElementById(button.getAttribute("aria-controls"));
  if (!button || !panel) return;
  button.addEventListener("click", () => {
    const open = button.getAttribute("aria-expanded") === "true";
    button.setAttribute("aria-expanded", String(!open));
    panel.hidden = open;
  });
}

document.querySelectorAll(".row").forEach(setUpRow);
