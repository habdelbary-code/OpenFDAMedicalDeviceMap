# OpenFDAMedicalDeviceMap

[![CI](https://github.com/habdelbary-code/OpenFDAMedicalDeviceMap/actions/workflows/ci.yml/badge.svg)](https://github.com/habdelbary-code/OpenFDAMedicalDeviceMap/actions/workflows/ci.yml)

Shows, for selected FDA product codes, how many medical device records on the US market are labelled single-use and how many are not, using openFDA UDI data.

**Status:** in development.

## Question

For selected device types, what share of products on the US market is declared single-use, and which products are not?

Products are counted as UDI records (see Definitions).

## Data source

The [openFDA device UDI endpoint](https://open.fda.gov/apis/device/udi/), which publishes the FDA's Global Unique Device Identification Database (GUDID). openFDA states that the endpoint is updated weekly. Each build records the `meta.last_updated` date of the data it used.

How the endpoint actually behaves, where that differs from its documentation, is recorded in [docs/api-contract.md](docs/api-contract.md).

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

## Definitions

- **Record:** one entry in the UDI database, identified by its primary device identifier. A record describes one version or model of a device. It is not a product line and not a unit sold.
- **On the market:** a record whose commercial distribution status is "In Commercial Distribution". Headline figures use these records only.
- **Single-use:** the company has set the record's single-use field to true. openFDA's field reference describes this as a device "intended for one use or on a single patient during a single procedure".
- **Not labelled single-use:** the single-use field is false. This means only that the company did not declare the device single-use. The project never calls these products "reusable", because the field does not show that a product can be reused.
- **Not stated:** the single-use field is missing or holds anything other than true or false. It is reported separately and is never counted as false.
- **Single-use share:** single-use records ÷ (single-use records + not-labelled-single-use records), for records on the market. "Not stated" records are excluded from both parts and shown beside the share.
- **Reprocessed:** a product code whose official FDA name marks it as reprocessed (role "reprocessed" in the scope table). It is placed in the same family as the original device codes, so the two can be shown side by side. It is never combined with them.

## Outputs

- A web API that returns these figures for each product code, grouped by family, with record counts beside every share.
- A web page that presents the same figures and these definitions.

Both are built from one committed data file. Neither calls openFDA when someone uses them.

## Limits

1. This is US registration data. It shows which products are registered for the US market, not what the NHS or any other buyer purchases or uses.
2. A record is a version or model, so a product sold in several sizes can count several times.
3. Companies submit the data. openFDA states that it is not validated and must not be relied on for decisions about medical care.
4. "Not labelled single-use" does not show that a product can be reused safely.
5. One device can carry several product codes, so figures for different codes must not be added together.
6. This project is independent of the FDA and is not endorsed by it.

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
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m device_map.load        # builds data/devices.db
.venv/bin/uvicorn device_map.api:app       # http://127.0.0.1:8000
```

Tests: `.venv/bin/pytest`, `node --test tests/js/*.test.mjs`, and the browser tests with `.venv/bin/playwright install chromium` then `.venv/bin/pytest -m e2e`.

## Licence

MIT. See [LICENSE](LICENSE).
