"""A small SYNTHETIC dataset for query and API tests. Not real devices.

Code AAA: mixed values, one not stated, one discontinued device, one kit.
Code BBB: shares device 0000000000006 with AAA.
Code CCC: no devices at all.
"""

import csv
import gzip
import io
import json

from device_map import config, load

COLUMNS = [
    "di", "brand_name", "company_name", "version_or_model_number", "product_code",
    "is_single_use", "is_sterile", "is_sterilization_prior_use", "is_kit",
    "distribution_status", "publish_date",
]  # fmt: skip
ON, OFF = "In Commercial Distribution", "Not in Commercial Distribution"
#        di               brand  company  code   single   kit      status
SYNTHETIC = [
    ("0000000000001", "B1", "SYNTH X", "AAA", "True", "False", ON),
    ("0000000000002", "B1", "SYNTH X", "AAA", "True", "False", ON),
    ("0000000000003", "B2", "SYNTH Y", "AAA", "False", "False", ON),
    ("0000000000004", "B4", "SYNTH Z", "AAA", "", "False", ON),  # not stated
    ("0000000000005", "B5", "SYNTH X", "AAA", "True", "False", OFF),  # discontinued
    ("0000000000006", "B3", "SYNTH Y", "AAA", "False", "True", ON),  # kit, two codes
    ("0000000000006", "B3", "SYNTH Y", "BBB", "False", "True", ON),
    ("0000000000007", "B7", "SYNTH W", "BBB", "True", "False", ON),
]
CODES = (
    config.ProductCode("AAA", "Family A", "original", "Synthetic A", "000.0001", "2"),
    config.ProductCode("BBB", "Family A", "reprocessed", "Synthetic B", "000.0001", "2"),
    config.ProductCode("CCC", "Family B", "original", "Synthetic C", "", "U"),
)


def write_dataset(tmp_path):
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(COLUMNS)
    for di, brand, company, code, single, kit, status in SYNTHETIC:
        writer.writerow([di, brand, company, "", code, single, "", "", kit, status, "2020-01-01"])
    devices = tmp_path / "devices.csv.gz"
    devices.write_bytes(gzip.compress(text.getvalue().encode()))
    summary = tmp_path / "dataset.json"
    summary.write_text(
        json.dumps(
            {
                "last_updated": "2000-01-01",
                "rows": len(SYNTHETIC),
                "unique_devices": len({row[0] for row in SYNTHETIC}),
                "product_codes": ["AAA", "BBB", "CCC"],
            }
        )
    )
    return devices, summary


def load_synthetic(engine, tmp_path) -> None:
    devices, summary = write_dataset(tmp_path)
    load.load(engine, devices, summary, CODES)
