// Calculations and wording only. This module never touches the page, so Node can test it.

const numbers = new Intl.NumberFormat("en-GB");
const fullDate = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});
const shortDate = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

// Below this many records with a stated label, a share moves a lot with each record.
// An engineering choice taken from the playbook, not an established standard.
export const SMALL_GROUP = 30;

/**
 * Split `size` cells between counts so they always add up to `size`
 * (largest remainder; ties go to the earlier count).
 */
export function toCells(counts, size = 100) {
  const total = counts.reduce((a, b) => a + b, 0);
  if (total === 0) return counts.map(() => 0);
  const exact = counts.map((n) => (n * size) / total);
  const cells = exact.map(Math.floor);
  const order = exact
    .map((x, i) => [x - Math.floor(x), i])
    .sort((a, b) => b[0] - a[0] || a[1] - b[1]);
  const left = size - cells.reduce((a, b) => a + b, 0);
  for (let k = 0; k < left; k += 1) cells[order[k][1]] += 1;
  return cells;
}

/**
 * Cells for the strip: [single-use, not labelled]. A group that is not all one kind never
 * shows as 0 or 100 cells, so the strip agrees with the "<1%" and ">99%" labels.
 */
export function stripCells(singleUse, notLabelled) {
  const [filled, open] = toCells([singleUse, notLabelled]);
  if (singleUse > 0 && notLabelled > 0) {
    const clamped = Math.min(99, Math.max(1, filled));
    return [clamped, 100 - clamped];
  }
  return [filled, open];
}

/** A share between 0 and 1 as a whole percentage, never a false 0% or 100%. */
export function formatShare(share) {
  if (share === null || share === undefined || Number.isNaN(share)) return "No data";
  if (share <= 0) return "0%";
  if (share >= 1) return "100%";
  if (share < 0.01) return "<1%";
  if (share > 0.99) return ">99%";
  return `${Math.round(share * 100)}%`;
}

export function formatCount(n) {
  return numbers.format(n);
}

/** "1 record", "2,238 records". */
export function plural(n, one, many = `${one}s`) {
  return `${formatCount(n)} ${n === 1 ? one : many}`;
}

/** "2026-12-01" as "1 December 2026"; anything else unchanged. */
export function formatDate(iso, style = "full") {
  if (typeof iso !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return iso ?? "";
  const date = new Date(`${iso}T00:00:00Z`);
  if (Number.isNaN(date.getTime())) return iso;
  return (style === "short" ? shortDate : fullDate).format(date);
}

/** Wording for a true/false/missing value. Missing stays "Not stated" (D5). */
export function yesNo(value) {
  if (value === true) return "Yes";
  if (value === false) return "No";
  return "Not stated";
}

export const LABELS = {
  single_use: "Single-use",
  not_labelled: "Not labelled single-use",
  not_stated: "Not stated",
};

/** The label key for a record's is_single_use value. */
export function labelKey(isSingleUse) {
  if (isSingleUse === true) return "single_use";
  if (isSingleUse === false) return "not_labelled";
  return "not_stated";
}

export function roleWord(role) {
  return role === "reprocessed" ? "Reprocessed" : "Original";
}

/** Families in alphabetical order; within one, original before reprocessed, then by code. */
export function groupByFamily(codes) {
  const families = new Map();
  for (const c of codes) {
    if (!families.has(c.family)) families.set(c.family, []);
    families.get(c.family).push(c);
  }
  const rank = (c) => (c.role === "original" ? 0 : 1);
  return [...families.keys()]
    .sort((a, b) => a.localeCompare(b, "en-GB"))
    .map((family) => ({
      family,
      codes: families
        .get(family)
        .sort((a, b) => rank(a) - rank(b) || a.code.localeCompare(b.code)),
    }));
}

/**
 * Codes in the order the overview's sort control asks for. Codes with no share sort last
 * whichever way the share is sorted.
 */
export function sortCodes(codes, by) {
  const list = [...codes];
  const byCode = (a, b) => a.code.localeCompare(b.code);
  const share = (c) => c.single_use_share;
  if (by === "share-desc" || by === "share-asc") {
    const sign = by === "share-desc" ? -1 : 1;
    return list.sort((a, b) => {
      if (share(a) === null || share(b) === null) {
        return (share(a) === null) - (share(b) === null) || byCode(a, b);
      }
      return sign * (share(a) - share(b)) || byCode(a, b);
    });
  }
  if (by === "records") return list.sort((a, b) => b.total - a.total || byCode(a, b));
  return list.sort(byCode);
}

/** Codes whose code or name contains `text` (any case), and whose role matches. */
export function filterCodes(codes, text = "", role = "all") {
  const needle = text.trim().toLowerCase();
  return codes.filter(
    (c) =>
      (role === "all" || c.role === role) &&
      (needle === "" ||
        c.code.toLowerCase().includes(needle) ||
        c.name.toLowerCase().includes(needle)),
  );
}

/** Whether a code's share rests on too few records to read much into. */
export function isSmallGroup(c) {
  const stated = c.single_use + c.not_labelled;
  return stated > 0 && stated < SMALL_GROUP;
}

/**
 * Which view an address asks for. Only "#XXX" for a known code opens a code; anything
 * else that is not a known view returns null and is ignored.
 */
export function parseRoute(hash, knownCodes) {
  if (hash === "" || hash === "#" || hash === "#overview") return { view: "overview" };
  if (hash === "#method") return { view: "method" };
  if (/^#[A-Z]{3}$/.test(hash) && knownCodes.has(hash.slice(1))) {
    return { view: "code", code: hash.slice(1) };
  }
  return null;
}

export const DEFAULT_RECORD_QUERY = Object.freeze({
  q: "",
  label: "",
  kit: "",
  company: "",
  published_from: "",
  published_to: "",
  sort: "brand",
  order: "asc",
  page: 1,
  per_page: 25,
});

/** Query string for the records endpoint. Empty filters are left out. */
export function recordsQuery(state) {
  const params = new URLSearchParams();
  for (const key of ["q", "label", "kit", "company", "published_from", "published_to"]) {
    const value = typeof state[key] === "string" ? state[key].trim() : "";
    if (value !== "") params.set(key, value);
  }
  params.set("sort", state.sort);
  params.set("order", state.order);
  params.set("page", String(state.page));
  params.set("per_page", String(state.per_page));
  return params.toString();
}

/** How many filters differ from the default (sorting and paging do not count). */
export function activeFilterCount(state) {
  return ["q", "label", "kit", "company", "published_from", "published_to"].filter(
    (key) => (state[key] ?? "").trim() !== "",
  ).length;
}

/** "Showing 26–50 of 2,238 records", or a sentence for none. */
export function rangeText(page, perPage, total) {
  if (total === 0) return "No records match";
  const first = (page - 1) * perPage + 1;
  const last = Math.min(page * perPage, total);
  if (first > total) return `No records on this page. ${plural(total, "record")} match`;
  return `Showing ${formatCount(first)}–${formatCount(last)} of ${plural(total, "record")}`;
}

export function pageCount(total, perPage) {
  return Math.max(1, Math.ceil(total / perPage));
}

/** Plain-language label for the strip, read by screen readers. */
export function stripLabel(singleUse, notLabelled) {
  const [filled] = stripCells(singleUse, notLabelled);
  return `About ${filled} in every 100 products declared single-use`;
}

/**
 * Three facts for the landing page, worked out from the data: the highest and lowest
 * single-use share and the most records. Small groups are left out of the share facts,
 * because a handful of records can give an extreme share. Ties go to the earlier code.
 */
export function highlights(codes) {
  const byCode = [...codes].sort((a, b) => a.code.localeCompare(b.code));
  const rated = byCode.filter((c) => c.single_use_share !== null && !isSmallGroup(c));
  const pick = (list, better) => list.reduce((best, c) => (best === null || better(c, best) ? c : best), null);
  return {
    highest: pick(rated, (c, best) => c.single_use_share > best.single_use_share),
    lowest: pick(rated, (c, best) => c.single_use_share < best.single_use_share),
    largest: pick(byCode, (c, best) => c.total > best.total),
  };
}
