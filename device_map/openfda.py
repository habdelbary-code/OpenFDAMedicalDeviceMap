"""Small openFDA client: one session, safe GET, search_after paging and count queries.

Observed behaviour this relies on is recorded in docs/api-contract.md.
"""

import time
from collections.abc import Iterator
from dataclasses import dataclass
from urllib.parse import urlencode, urlsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE = "https://api.fda.gov/device/udi.json"
TIMEOUT = (5, 60)  # seconds to connect, seconds to read; GCJ pages are large
PAUSE = 0.3  # seconds between pages, which keeps us under 240 requests a minute


class OpenFDAError(RuntimeError):
    """A request failed. The message never contains a URL or the key."""


@dataclass(frozen=True)
class Page:
    raw: bytes  # the body exactly as received, for saving
    data: dict


def check_url(url: str) -> str:
    """Return url unchanged if it points at https://api.fda.gov, otherwise refuse it."""
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname != "api.fda.gov":
        raise OpenFDAError("Refusing to follow a link outside https://api.fda.gov")
    return url


def session(key: str | None, retries: int = 5, backoff: float = 1.0) -> requests.Session:
    """Return a session that retries rate limits and server errors.

    The key travels as a basic-auth username (documented by openFDA), so it never appears
    in a URL, a log line or an exception.
    """
    s = requests.Session()
    if key:
        s.auth = (key, "")
    retry = Retry(
        total=retries,
        backoff_factor=backoff,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
        raise_on_status=False,
    )
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s


def _is_not_found(response: requests.Response) -> bool:
    try:
        return response.json()["error"]["code"] == "NOT_FOUND"
    except (ValueError, KeyError, TypeError):
        return False


def get(
    s: requests.Session, url: str, params: dict | None = None, *, first_page: bool = True
) -> requests.Response | None:
    """GET a URL on api.fda.gov. Return None when openFDA says nothing matches.

    openFDA answers "no matches" with HTTP 404 and error code NOT_FOUND. That is only
    believable on a first page: a 404 part-way through paging means the data moved.
    """
    check_url(url)
    try:
        # Redirects are refused: a 3xx could lead off api.fda.gov.
        response = s.get(url, params=params, timeout=TIMEOUT, allow_redirects=False)
    except requests.RequestException as exc:
        raise OpenFDAError(f"Network error: {type(exc).__name__}") from None
    if response.status_code == 404 and first_page and _is_not_found(response):
        return None
    if not response.ok:
        raise OpenFDAError(f"openFDA returned HTTP {response.status_code}")
    return response


def code_search(code: str) -> str:
    return f'product_codes.code:"{code}"'


def pages(
    s: requests.Session, search: str, limit: int = 1000, pause: float = PAUSE
) -> Iterator[Page]:
    """Yield every page for a search by following the Link header unchanged."""
    url: str | None = BASE + "?" + urlencode({"search": search, "limit": limit})
    first = True
    while url:
        response = get(s, url, first_page=first)
        if response is None:
            return
        yield Page(raw=response.content, data=response.json())
        # The API's own next link carries search_after and skip=0; it is used as given.
        url = response.links.get("next", {}).get("url")
        first = False
        if url:
            time.sleep(pause)


def count(s: requests.Session, search: str, field: str) -> list[dict]:
    """Return openFDA's count results (term and count) for a field, or [] if nothing matches."""
    response = get(s, BASE, params={"search": search, "count": field})
    return [] if response is None else response.json()["results"]
