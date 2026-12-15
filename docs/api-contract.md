# openFDA device UDI: observed behaviour

This file records what the live API did, not what the documentation says. Where they differ, this file wins; re-check it when `meta.last_updated` changes.

- **Observed:** 2026-12-15
- **`meta.last_updated`:** 2026-12-01
- **Endpoint:** `https://api.fda.gov/device/udi.json`
- **Test code:** FYA (surgical gown)
- **Key:** sent as a basic-auth username (documented on open.fda.gov/apis/authentication), so it never appears in a URL. In the queries below it is shown as the `api_key` parameter, with the value `YOUR_KEY`.

## Hand-written count query

Single-use split for one product code, records in commercial distribution only:

```text
https://api.fda.gov/device/udi.json?api_key=YOUR_KEY
  &search=product_codes.code:"FYA"+AND+commercial_distribution_status.exact:"In Commercial Distribution"
  &count=is_single_use
```

Observed result: `[{"term": 1, "count": 1693}, {"term": 0, "count": 545}]`, which matches the totals counted record by record from a full download.

`.exact` on `commercial_distribution_status` is required. Without it, the phrase also matches "Not **in Commercial Distribution**" and the filter has no effect (see question c).

## Answers

### a. Does a query with the key succeed?

`?search=product_codes.code:"FYA"&limit=1` → HTTP 200. `meta` holds `disclaimer`, `terms`, `license`, `last_updated` ("2026-12-01") and `results` (`skip`, `limit`, `total`).

### b. Total for FYA; does `.exact` give the same total?

| Search | Status | `meta.results.total` |
|---|---|---|
| `product_codes.code:"FYA"` | 200 | 2885 |
| `product_codes.code.exact:"FYA"` | 200 | 2885 |

The totals are the same.

### c. What does `count=is_single_use` return?

| Query | Status | Result |
|---|---|---|
| `search=product_codes.code:"FYA"&count=is_single_use` | 200 | `[{"term": 1, "count": 2007}, {"term": 0, "count": 878}]` |
| `search=product_codes.code:"FYA"&count=is_single_use.exact` | 404 | `{"code": "NOT_FOUND", "message": "Nothing to count"}` |

- **Count terms are the JSON numbers `1` and `0`.** They are not `"true"` and `"false"`, and not JSON booleans. In the records themselves, the same field is the string `"true"` or `"false"`.
- 2007 + 878 = 2885, the search total, so every FYA record has a value. No FYA record is missing `is_single_use`. That is a finding for this code, not a guarantee for others.
- A `count` response's `meta` has no `results` block, so it has no total.

**The commercial-distribution filter:**

| Search (with `product_codes.code:"FYA" AND …`) | Total |
|---|---|
| `commercial_distribution_status:"In Commercial Distribution"` | 2885 (wrong: matches every record) |
| `commercial_distribution_status:"Not in Commercial Distribution"` | 647 |
| `commercial_distribution_status.exact:"In Commercial Distribution"` | 2238 |
| `commercial_distribution_status.exact:"Not in Commercial Distribution"` | 647 |

- 2238 + 647 = 2885, and both figures match the record-level counts.
- `count=commercial_distribution_status` gives HTTP 500, `SERVER_ERROR`, because it is a text field. `count=commercial_distribution_status.exact` works and returns the two values above.

### d. Exactly one "Primary" identifier? Which key is unique?

Checked on all 2885 FYA records from the full download (question g):

- Every record has exactly one identifier with `type` "Primary", and the 2885 primary DIs are all distinct.
- Primary DIs are strings. 1355 of them start with `0`, so **they must be stored as text**.
- **`record_key` is absent from every record**, although the documentation lists it. `public_device_record_key` is present in every record and has 2885 distinct values. It does not appear in the documentation's field list.
- Other identifier types seen: Package (1566), Unit of Use (732), Direct Marking (1).

Either `public_device_record_key` or the primary DI identifies a record uniquely.

### e. Are the fields we need always present?

| Field | Missing | Empty or null | Values |
|---|---|---|---|
| brand_name | 0 | 0 | text |
| company_name | 0 | 0 | text |
| version_or_model_number | **2** | 0 | text |
| is_single_use | 0 | 0 | "true" 2007, "false" 878 |
| is_kit | 0 | 0 | "true" 121, "false" 2764 |
| commercial_distribution_status | 0 | 0 | "In Commercial Distribution" 2238, "Not in Commercial Distribution" 647 |
| publish_date | 0 | 0 | text date |
| sterilization.is_sterile | 0 | 0 | "true" 1542, "false" 1343 |
| sterilization.is_sterilization_prior_use | 0 | 0 | "true" 845, "false" 2040 |

All true/false fields arrive as the strings `"true"` and `"false"`, even though the field reference types them as boolean. `record_status` was "Published" for every record.

### f. More than one product code? Kits?

- 112 records carry more than one product code: 105 have 2, 2 have 3 and 5 have 4.
- The other codes most often seen with FYA are FRL (76), LRO (10), KKX (10), KKK (9), FME (9) and OEA (6).
- 121 records are kits (`is_kit` "true").

### g. Does following the `Link` header give every record?

`?search=product_codes.code:"FYA"&limit=1000` (no skip, no sort). The `rel="next"` link was followed until there was no `Link` header.

- 3 pages (1000, 1000, 885), all HTTP 200.
- **2885 records, 2885 distinct `public_device_record_key`, equal to `meta.results.total`.** Paging was complete without a sort field, so no sorted run was needed.
- The next-page link that the API generates contains `limit`, `search`, `search_after` **and `skip=0`**. The documentation says `skip` and `search_after` "do not work together", but the API adds `skip=0` itself and paging still worked. Follow the link unchanged and never add or change `skip`.

This was one run on one code with three pages. It does not show that page order is stable across runs, or that it holds for codes over 26,000 records.

### h. Does the next-page URL contain the API key?

With the key sent as `api_key=YOUR_KEY` (one request): HTTP 200. The `Link` header is present, and it contains **neither the key nor an `api_key` parameter**. A client that sends the key as a parameter must therefore add it again to every next-page request. Sending it in the basic-auth header avoids this.

### i. What comes back when nothing matches?

| Query | Status | Body |
|---|---|---|
| `search=product_codes.code:"ZZZ"&limit=1` | 404 | `{"error": {"code": "NOT_FOUND", "message": "No matches found!"}}` |
| `search=product_codes.code:"ZZZ"&count=is_single_use` | 404 | same |

An empty result is an HTTP 404, not a 200 with an empty list. Code must treat "no matches" separately from a real error.

## Differences from the documentation

1. The field reference types the true/false fields as boolean. Records hold the strings `"true"`/`"false"`, and count queries return the numbers `1`/`0`.
2. `record_key` is documented but absent. `public_device_record_key` is present but undocumented.
3. The documentation says not to combine `skip` and `search_after`. The API's own next link carries `skip=0`.
4. Phrase search on `commercial_distribution_status` matches inside the longer value. `.exact` is required.
5. The documentation does not say that an empty result is a 404 `NOT_FOUND`.
