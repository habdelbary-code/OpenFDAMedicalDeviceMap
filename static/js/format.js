// Calculations only. This module never touches the page, so Node can test it.

/**
 * How many of 100 cells to fill for a share between 0 and 1.
 * A share above 0 never shows as 0 cells, and a share below 1 never shows as 100,
 * so the strip agrees with the "<1%" and ">99%" labels.
 */
export function cellsFor(share) {
  if (share === null || share === undefined || Number.isNaN(share)) return null;
  if (share <= 0) return 0;
  if (share >= 1) return 100;
  return Math.min(99, Math.max(1, Math.round(share * 100)));
}

/** Format a share as a whole percentage, never showing a false 0% or 100%. */
export function formatShare(share) {
  if (share === null || share === undefined || Number.isNaN(share)) return "No data";
  if (share <= 0) return "0%";
  if (share >= 1) return "100%";
  if (share < 0.01) return "<1%";
  if (share > 0.99) return ">99%";
  return `${Math.round(share * 100)}%`;
}
