# OpenFDAMedicalDeviceMap

For 14 FDA device types, this shows how many medical device records on the US market are labelled single-use and how many are not, using openFDA's device UDI data.

**Public site:** not deployed yet. The link will be added here.

[![CI](https://github.com/habdelbary-code/OpenFDAMedicalDeviceMap/actions/workflows/ci.yml/badge.svg)](https://github.com/habdelbary-code/OpenFDAMedicalDeviceMap/actions/workflows/ci.yml)

![The overview page on a desktop: a sidebar listing the device types by family, a navy header with drawings of six device families, three highlight cards (highest share, lowest share, most records), and the start of a bar chart of the single-use share for each device type.](docs/images/overview-desktop.png)

<img src="docs/images/overview-phone.png" width="280" alt="The overview on a phone: a menu button replaces the sidebar, and the header is followed by the highlight cards, one above another.">

## Three findings

From openFDA release 2026-12-01, records in commercial distribution only. Each finding, with the query that reproduces it, the tests it was put through and another explanation for the pattern, is in [docs/findings.md](docs/findings.md), along with five other candidates.

1. **Laparoscopes are mostly not labelled single-use.** Only 12.0% of GCJ laparoscope records are labelled single-use (2,572 of 21,414). Of the 18,842 that are not, 93.3% say the device must be sterilised before use. Counted by company rather than by record, the picture changes: 56 of 170 companies (32.9%) list only single-use records. A few large makers register many models.
2. **Reprocessed codes are small next to their originals, and labelled single-use themselves.** NLM (reprocessed laparoscopes) has 241 records from 3 companies, all labelled single-use. NLQ (reprocessed ultrasonic instruments) has 18 records from 2 companies. Their original codes have 21,414 and 603 records. Reprocessors may register under the original codes or use one record for many models, so these codes may understate reprocessing.
3. **A quarter of surgical gown records are not labelled single-use, from few companies.** 75.6% of FYA surgical gown records are labelled single-use (1,693 of 2,238). Of the 545 that are not, 80.9% say the gown must be sterilised before use. They come from 12 of 68 companies, and the top three hold 74.5% of them.

None of these says anything about what the NHS buys or uses. "Not labelled single-use" does not show that a device can be reused.

## Run it

With Docker, from a fresh clone (no API key or settings file needed):

```bash
docker compose up --build
```

This starts PostgreSQL, loads `data/processed/devices.csv.gz` into it once, then serves the page at <http://127.0.0.1:8080> and the API documentation at <http://127.0.0.1:8080/docs>. Stop it with `docker compose down`; the database volume is kept.

The API documentation pages (`/docs` and `/redoc`) are FastAPI's own. They load their scripts and styles from a public CDN, so they are exempt from the content security policy that every other page has. The dashboard itself makes no requests to other sites.

The same image runs on its own with a read-only SQLite database built in, which is how it is deployed:

```bash
docker build -t single-use-device-map .
docker run --rm -p 127.0.0.1:8080:8080 single-use-device-map
```

Without Docker, on Python 3.13:

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m device_map.load        # builds data/devices.db
.venv/bin/uvicorn device_map.api:app       # http://127.0.0.1:8000
```

Tests: `.venv/bin/pytest`, `node --test tests/js/*.test.mjs`, and the browser tests with `.venv/bin/playwright install chromium` then `.venv/bin/pytest -m e2e`.

Downloading fresh data from openFDA needs a free API key in `.env` (see `.env.example`). Only the data pipeline uses it; the web app never calls openFDA.

## Architecture

```mermaid
flowchart LR
    api["openFDA device UDI API"]
    raw["data/raw/<br>(not committed)"]
    counts["api_counts.csv<br>(openFDA's own counts)"]
    csv["data/processed/devices.csv.gz<br>(committed)"]
    pg[("PostgreSQL<br>Docker Compose")]
    lite[("SQLite, read-only<br>inside the image")]
    app["FastAPI<br>/api and the static page"]
    browser["Browser"]

    api -- "fetch" --> raw
    api -- "counts" --> counts
    raw -- "clean" --> csv
    counts -- "must match exactly" --> csv
    csv -- "load" --> pg
    csv -- "load at image build" --> lite
    pg --> app
    lite --> app
    app --> browser
```

Only the steps left of the committed CSV touch openFDA, and they run on a developer's machine. One FastAPI app serves both the API and the page from one origin (decision D1). The page is plain HTML, CSS and JavaScript modules with no build step (D2). The design decisions are recorded in [docs/decisions.md](docs/decisions.md).

## How the data was checked

- **Complete downloads.** A download counts as complete only when the number of distinct primary identifiers equals the total openFDA reports for the code. The record key is checked as well, and the build stops if the two disagree (D8).
- **Independent counts.** `python -m device_map.counts` asks openFDA's count endpoint for each code's single-use split, for all records and for records on the market. The cleaned data must equal these counts exactly, with no tolerance, or nothing is written.
- **One release.** Every download, count and output must carry the same openFDA `last_updated` date, or the build stops.
- **Same answer from both databases.** CI loads the committed CSV into PostgreSQL and into SQLite and compares the API's responses from both.
- **Tests.** Python, JavaScript and browser tests run offline in CI, on every push. The browser tests check keyboard use, the page's security policy, and that untrusted company and brand names are shown as text.

How the openFDA endpoint actually behaves, where that differs from its documentation, is recorded in [docs/api-contract.md](docs/api-contract.md).

## Definitions

- **Record:** one entry in the UDI database, identified by its primary device identifier. A record describes one version or model of a device. It is not a product line and not a unit sold.
- **On the market:** a record whose commercial distribution status is "In Commercial Distribution". Headline figures use these records only.
- **Single-use:** the company has set the record's single-use field to true. openFDA's field reference describes this as a device "intended for one use or on a single patient during a single procedure".
- **Not labelled single-use:** the single-use field is false. This means only that the company did not declare the device single-use. The project never calls these products "reusable", because the field does not show that a product can be reused.
- **Not stated:** the single-use field is missing or holds anything other than true or false. It is reported separately and is never counted as false.
- **Single-use share:** single-use records ÷ (single-use records + not-labelled-single-use records), for records on the market. "Not stated" records are excluded from both parts and shown beside the share.
- **Reprocessed:** a product code whose official FDA name marks it as reprocessed (role "reprocessed" in the scope table). It is placed in the same family as the original device codes, so the two can be shown side by side. It is never combined with them.

## Scope

Generated from [config/product_codes.toml](config/product_codes.toml). Names are the FDA's official device names.

| Family | Code | FDA device name | Role | Regulation |
|---|---|---|---|---|
| Gowns | FYA | Gown, Surgical | original | 878.4040 |
| Gowns | FYC | Gown, Isolation, Surgical | original | 878.4040 |
| Drapes | KKX | Drape, Surgical, Antimicrobial | original | 878.4370 |
| Drapes | PUI | Drape, Surgical, Exempt | original | 878.4370 |
| Tourniquets | KCY | Tourniquet, Pneumatic | original | 878.5910 |
| Tourniquets | QGX | General Use Pneumatic Tourniquet | original | 878.5910 |
| Tourniquets | GAX | Tourniquet, Nonpneumatic | original | 878.5900 |
| Suction tubing | BYY | Tube, Aspirating, Flexible, Connecting | original | 880.6740 |
| Suction tubing | GAZ | Tubing, Noninvasive | original | 880.6740 |
| Ultrasonic instruments | LFL | Instrument, Ultrasonic Surgical | original | unclassified |
| Ultrasonic instruments | NLQ | Single-Use Reprocessed Ultrasonic Surgical Instruments | reprocessed | unclassified |
| Laparoscopic instruments | GCJ | Laparoscope, General & Plastic Surgery | original | 876.1500 |
| Laparoscopic instruments | NLM | Laparoscope, General & Plastic Surgery, Reprocessed | reprocessed | 876.1500 |
| Laparoscopic instruments | OCZ | Endoscopic Grasping/Cutting Instrument, Non-Powered | original | 876.1500 |

The FDA has no product code named for suction tubing. BYY and GAZ were chosen because suction and irrigation tubing is the most common device type among their records. GCJ covers laparoscopes and many laparoscopic instruments and accessories, not graspers alone.

## Limits

1. This is US registration data. It shows which products are registered for the US market, not what the NHS or any other buyer purchases or uses.
2. A record is a version or model, so a product sold in several sizes can count several times.
3. Companies submit the data. openFDA states that it is not validated and must not be relied on for decisions about medical care.
4. "Not labelled single-use" does not show that a product can be reused safely.
5. One device can carry several product codes, so figures for different codes must not be added together.
6. Company names are used as registered. Two spellings of one company count as two companies.
7. This project is independent of the FDA and is not endorsed by it.

## Licence and data attribution

The code is under the MIT licence. See [LICENSE](LICENSE).

Data provided by the U.S. Food and Drug Administration (<https://open.fda.gov>), from the [openFDA device UDI endpoint](https://open.fda.gov/apis/device/udi/). It publishes the FDA's Global Unique Device Identification Database (GUDID). openFDA releases its data into the public domain under CC0 ([terms](https://open.fda.gov/terms/)).

Public Sans is used under the SIL Open Font Licence; see [static/fonts/OFL.txt](static/fonts/OFL.txt).
