# Candidate findings

Eight candidate findings from the openFDA device UDI data, release 2026-12-01. Three will be chosen for the README.

## Read this first

- **Source and scope.** Every figure counts records in commercial distribution only (decision D6) and comes from this dataset alone. No NHS or other outside figure is used, and none of these findings says anything about what the NHS buys or uses.
- **What a record is.** A record is one version or model (one device identifier), not a product line or a unit sold. A company that registers every size and colour separately has many records.
- **What the label means.** "Not labelled single-use" means only that the company did not declare the device single-use. It does not show that the device can be reused.
- **No totals across codes.** One device can carry several product codes, so figures are compared between codes but never added.
- **Share.** single-use ÷ (single-use + not labelled single-use). In all 14 codes, every record on the market states the single-use value, so "not stated" is zero throughout and the denominator equals all records for the code.
- **Small groups.** A code with fewer than 30 records stating the value is a small group (`SMALL_GROUP` in `static/js/format.js`). That threshold is an engineering choice, not a statistical standard.

## The two robustness tests

Each finding was checked against two alternative ways of counting:

- **Without kits:** the share recalculated with kits removed. Kits stay in the headline figures (decision D9).
- **By company:** the share of companies whose records for the code are all labelled single-use, out of all companies with records for the code.

  Company names are used exactly as registered and are not merged. Two spellings of one company therefore count as two companies.

## Findings

### 1. Laparoscopes are mostly not labelled single-use

Only 12.0% of GCJ laparoscope records are labelled single-use (2,572 of 21,414). Of the 18,842 records that are not, 17,579 (93.3%) say the device must be sterilised before use.

- **Route:** reuse. Devices not labelled single-use, most of them sterilised before each use, already make up most of this code's records. The single-use records are the smaller target.
- **Without kits:** 9.4% (1,949 of 20,711). This is the only code that moves by more than 2 points (D9).
- **By company:** changes the picture. 56 of 170 companies (32.9%) list only single-use records, so single-use is much more common across companies than across records.
- **Other explanation:** a few large makers of reusable optics register many models. The top three companies hold 45.5% of the not-labelled records, which inflates the not-labelled count without meaning that more companies make such devices.
- **Reproduce:** `GET /api/product-codes/GCJ` for the share. `GET /api/product-codes/GCJ/records?label=single_use&kit=false&per_page=1` and `...?label=not_labelled&kit=false&per_page=1` for the kit test: read `total`. The SQL sections below cover sterilisation and the company count.

### 2. Gowns: a quarter of surgical gown records are not labelled single-use, from few companies

75.6% of FYA surgical gown records are labelled single-use (1,693 of 2,238). Of the 545 that are not, 441 (80.9%) say the gown must be sterilised before use. For FYC isolation gowns, 130 of 131 records (99.2%) are labelled single-use.

- **Route:** reuse.
- **Without kits:** 74.5% (1,596 of 2,141). Little change.
- **By company:** changes the emphasis. 56 of 68 companies (82.4%) list only single-use records. The not-labelled records come from 12 companies, and the top three hold 74.5% of them.
- **Other explanation:** each size and colour of a gown has its own device identifier. A few makers with wide ranges of gowns that are sterilised before use can produce hundreds of records.
- **Reproduce:** `GET /api/product-codes/FYA` and `/api/product-codes/FYC`. `GET /api/product-codes/FYA/companies?limit=100` lists every company with its counts.

### 3. Surgical drapes are the most consistently single-use type studied

92.2% of KKX antimicrobial drape records (4,288 of 4,649) and 96.9% of PUI exempt drape records (5,557 of 5,733) are labelled single-use.

- **Route:** reuse. The single-use base is large. The registry shows few existing devices that are not labelled single-use: 361 records for KKX and 176 for PUI.
- **Without kits:** 91.5% (KKX) and 96.7% (PUI). Little change.
- **By company:** holds. 76 of 84 companies (90.5%) and 76 of 89 (85.4%) list only single-use records.
- **Other explanation:** drapes are often supplied in procedure packs. Packs registered under another code would not appear here, so this code may not show the whole drape market.
- **Reproduce:** `GET /api/product-codes/KKX` and `/api/product-codes/PUI`. Use `/companies?limit=100` for the company test.

### 4. Ultrasonic surgical instruments are mixed within most companies' ranges

56.7% of LFL records are labelled single-use (342 of 603). Of the 261 not labelled, 135 (51.7%) say the device must be sterilised before use.

- **Route:** redesign. Most companies register both single-use and not-labelled devices under this code.
- **Without kits:** 56.0% (332 of 593). Little change.
- **By company:** changes the picture. Only 3 of 18 companies (16.7%) list only single-use records, and 15 list at least one not-labelled record.
- **Other explanation:** the code may cover both generators or handpieces and the tips or shears that touch tissue. Not-labelled records that are never sterilised (126) could be equipment that never touches the patient, not reusable instruments.
- **Reproduce:** `GET /api/product-codes/LFL` and `/api/product-codes/LFL/companies?limit=100`. The SQL sections below cover sterilisation.

### 5. Reprocessed codes are small next to their originals, and labelled single-use themselves

NLM (reprocessed laparoscopes) has 241 records from 3 companies, all labelled single-use. NLQ (reprocessed ultrasonic instruments) has 18 records from 2 companies, 17 of them labelled single-use. Their original codes, GCJ and LFL, have 21,414 records from 170 companies and 603 from 18.

- **Route:** remanufacture. Reprocessed devices registered under their own codes are few. The single-use label does not stop a device being reprocessed: NLQ's official name is "Single-Use Reprocessed Ultrasonic Surgical Instruments".
- **Without kits:** NLM is 240 of 240 (one kit removed), and NLQ is unchanged.
- **By company:** both codes have too few companies for a company share to mean much. NLQ is also a small group (18 records).
- **Other explanation:** reprocessors may register one record for many original models, or register under the original code. Either would make reprocessing look smaller in these codes than it is.
- **Reproduce:** `GET /api/product-codes/NLM`, `/api/product-codes/NLQ`, `/api/product-codes/GCJ` and `/api/product-codes/LFL`: read `total`, `single_use` and `companies`.

### 6. Endoscopic graspers: three companies hold every record not labelled single-use

47.0% of OCZ records are labelled single-use (155 of 330). All 175 not-labelled records come from 3 of 18 companies, and all 175 say the device must be sterilised before use.

- **Route:** reuse.
- **Without kits:** unchanged, because the code has no kits.
- **By company:** reverses the picture. 15 of 18 companies (83.3%) list only single-use records. The near-even split across records comes from three companies' catalogues.
- **Other explanation:** those three companies may register every length and jaw style separately, while others register one record per family. If so, the share of records reflects how companies register, not the balance of the market.
- **Reproduce:** `GET /api/product-codes/OCZ` and `/api/product-codes/OCZ/companies?limit=100`.

### 7. Pneumatic tourniquets: half the companies list some devices not labelled single-use

71.2% of KCY records are labelled single-use (960 of 1,348). Only 28 of the 388 not-labelled records (7.2%) say the device must be sterilised before use. For GAX non-pneumatic tourniquets, 90.9% are labelled single-use (653 of 718).

- **Route:** reuse.
- **Without kits:** 71.5% (958 of 1,340). Little change.
- **By company:** changes the picture. 10 of 20 companies (50.0%) list only single-use records, lower than the share of records.
- **Other explanation:** KCY may include the tourniquet instruments (pumps and controllers) as well as cuffs. Not-labelled records could then be capital equipment, not reusable cuffs, which would also explain why so few are sterilised.
- **Reproduce:** `GET /api/product-codes/KCY`, `/api/product-codes/KCY/companies?limit=100` and `/api/product-codes/GAX`. The SQL sections below cover sterilisation.

### 8. Suction tubing: the data says little about reuse (weak result)

79.9% of BYY records (386 of 483) and 88.1% of GAZ records (502 of 570) are labelled single-use. Of BYY's 97 not-labelled records, 67 (69.1%) come from one company, and only 14 (14.4%) say the device must be sterilised before use.

- **Route:** reuse, weakly. The not-labelled records are few, mostly from one company and rarely sterilised. They do not point to an established reusable tubing market. They may be accessories, or a declaration left as false.
- **Without kits:** 79.7% (BYY) and 87.9% (GAZ). Little change.
- **By company:** 45 of 53 companies (84.9%) for BYY and 41 of 55 (74.5%) for GAZ list only single-use records.
- **Other explanation:** "not labelled single-use" is the company's own declaration. One company's practice in filling in the field could account for most of BYY's not-labelled records.
- **Reproduce:** `GET /api/product-codes/BYY`, `/api/product-codes/GAZ` and `/api/product-codes/BYY/companies?limit=100`.

## Reproducing the figures that have no API route

The API covers shares, kits (through `/records?kit=false`) and company counts for codes with up to 100 companies. The sterilisation counts and GCJ's 170 companies need SQL.

To run it, build the local database with `python -m device_map.load` (by default it writes `data/devices.db`). Then open it with `sqlite3 data/devices.db`. The SQL avoids anything specific to SQLite, but it has been checked only on SQLite.

### Not-labelled records that must be sterilised before use

Replace `GCJ` with the code you want.

```sql
SELECT COUNT(*) AS not_labelled,
       SUM(CASE WHEN d.is_sterilization_prior_use THEN 1 ELSE 0 END) AS sterilised_before_use
FROM device d JOIN device_product_code x ON x.di = d.di
WHERE x.code = 'GCJ' AND d.in_distribution AND d.is_single_use = FALSE;
```

### Companies whose records are all labelled single-use

```sql
SELECT COUNT(*) AS companies,
       SUM(CASE WHEN not_labelled = 0 THEN 1 ELSE 0 END) AS only_single_use
FROM (
  SELECT d.company_name,
         SUM(CASE WHEN d.is_single_use = FALSE THEN 1 ELSE 0 END) AS not_labelled
  FROM device d JOIN device_product_code x ON x.di = d.di
  WHERE x.code = 'GCJ' AND d.in_distribution
  GROUP BY d.company_name
) AS per_company;
```

### The three companies with the most not-labelled records, and their share of all of them

```sql
SELECT d.company_name, COUNT(*) AS not_labelled
FROM device d JOIN device_product_code x ON x.di = d.di
WHERE x.code = 'GCJ' AND d.in_distribution AND d.is_single_use = FALSE
GROUP BY d.company_name
ORDER BY not_labelled DESC
LIMIT 3;
```
