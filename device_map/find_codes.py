"""Look up FDA product codes in the openFDA device classification API.

python -m device_map.find_codes --name "suction"
python -m device_map.find_codes --regulation 878.4040
"""

import argparse

import requests

from device_map import settings

URL = "https://api.fda.gov/device/classification.json"
FIELDS = ("product_code", "device_name", "regulation_number", "device_class")


def build_search(name: str | None = None, regulation: str | None = None) -> str:
    value = name if name is not None else regulation
    if not value or '"' in value:
        raise SystemExit("Give a non-empty search term without double quotes.")
    field = "device_name" if name is not None else "regulation_number"
    return f'{field}:"{value}"'


def lookup(search: str) -> list[dict]:
    """Return matching classification records, or an empty list when nothing matches."""
    key = settings.openfda_api_key()
    # A basic-auth header keeps the key out of every URL; without a key, lower limits apply.
    auth = (key, "") if key else None
    try:
        response = requests.get(
            URL, params={"search": search, "limit": 1000}, auth=auth, timeout=30
        )
    except requests.RequestException as exc:
        raise SystemExit(f"Could not reach openFDA ({type(exc).__name__}).") from None
    body = response.json() if response.content else {}
    if response.status_code == 404 and body.get("error", {}).get("code") == "NOT_FOUND":
        return []
    if response.status_code != 200:
        raise SystemExit(f"openFDA classification lookup failed with HTTP {response.status_code}.")
    total = body["meta"]["results"]["total"]
    if total > len(body["results"]):
        print(f"Warning: showing {len(body['results'])} of {total} matches. Narrow the search.")
    return body["results"]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--name", help="words in the official device name")
    group.add_argument("--regulation", help="regulation number, such as 878.4040")
    args = parser.parse_args(argv)
    rows = lookup(build_search(args.name, args.regulation))
    if not rows:
        print("No matches.")
    for row in sorted(rows, key=lambda r: r.get("product_code", "")):
        print("\t".join(str(row.get(f, "")) for f in FIELDS))


if __name__ == "__main__":
    main()
