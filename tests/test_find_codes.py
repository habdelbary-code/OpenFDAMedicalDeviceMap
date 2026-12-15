"""Offline tests for the classification lookup. HTTP is mocked; no request reaches openFDA."""

import pytest
import requests
import responses

from device_map import find_codes, openfda


def fast_session():
    return openfda.session(None, backoff=0)


def test_build_search_by_name_and_regulation():
    assert find_codes.build_search(name="suction") == 'device_name:"suction"'
    assert find_codes.build_search(regulation="878.4040") == 'regulation_number:"878.4040"'


def test_build_search_rejects_quotes():
    with pytest.raises(SystemExit):
        find_codes.build_search(name='gown" OR "x')


@responses.activate
def test_no_match_returns_empty_list():
    # Shape observed for the UDI endpoint (docs/api-contract.md, question i).
    responses.get(
        find_codes.URL,
        status=404,
        json={"error": {"code": "NOT_FOUND", "message": "No matches found!"}},
    )
    assert find_codes.lookup('device_name:"zzz"', fast_session()) == []


@responses.activate
def test_server_error_message_has_no_url():
    responses.get(find_codes.URL, status=500, json={"error": {"code": "SERVER_ERROR"}})
    with pytest.raises(SystemExit) as excinfo:
        find_codes.lookup('device_name:"gown"', fast_session())
    assert "HTTP 500" in str(excinfo.value)
    assert "api.fda.gov" not in str(excinfo.value)


@responses.activate
def test_network_error_message_has_no_url():
    responses.get(find_codes.URL, body=requests.ConnectionError("https://api.fda.gov/..."))
    with pytest.raises(SystemExit) as excinfo:
        find_codes.lookup('device_name:"gown"', fast_session())
    assert "api.fda.gov" not in str(excinfo.value)
