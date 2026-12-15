# Decisions

Read this before changing code. Do not reverse a decision without agreement; add a new row that replaces it instead.

| ID | Decision | Reason |
|---|---|---|
| D1 | One FastAPI app serves both the API and the static front-end files. | Same origin, one deployment, no CORS. |
| D2 | The front-end is plain HTML, CSS and JavaScript modules, with no framework and no build step. | Fewer dependencies, and every line can be read and explained. |
| D3 | PostgreSQL runs locally through Docker Compose. The public deployment uses a read-only SQLite file built into the image. | The data does not change at runtime, so a hosted database would add cost and setup for no benefit. |
| D4 | `data/processed/devices.csv.gz` is committed and is the only input to either database. Raw API responses are not committed. | Both databases are built from the same file, so they agree. Raw downloads are large and can be fetched again. |
| D5 | A missing true/false value stays missing ("not stated"). It is never treated as false. | Treating a blank as false would overstate the products not labelled single-use. |
| D6 | Headline figures cover records "In Commercial Distribution". Share = single-use / (single-use + not labelled single-use). "Not stated" is reported separately. | Discontinued products would inflate the figures, and blanks are not evidence either way. |
| D7 | Product codes carry a family and a role (original or reprocessed). | Reprocessed devices have their own product codes, and one device type can span several codes. |
| D8 | A record is identified by its primary identifier (the `identifiers` entry with `type` "Primary"), stored as text. A download is complete only when the number of distinct primary identifiers equals `meta.results.total`. `public_device_record_key` is checked too, and the build stops if the two counts disagree. | The primary identifier is the documented main lookup and is printed on the device label. In the 2026-12-15 check it was unique for all 2,885 FYA records. 1,355 of them begin with 0, so they cannot be stored as numbers. `record_key` is documented but absent, and `public_device_record_key` is undocumented (see `docs/api-contract.md`). |
| D9 | Kits stay in the headline single-use share. The kit count is shown beside each share. | Figures then match what anyone gets from openFDA. In the 2026-12-01 release, excluding kits moved one code by more than 2 points: GCJ, from 12.0% to 9.4%, with 703 kits. Every other code moved by 1.1 points or less. |
