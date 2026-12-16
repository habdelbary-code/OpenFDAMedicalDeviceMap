"""Browser tests of the page, against SYNTHETIC data (see conftest.py). Run: pytest -m e2e

Expected figures for AAA on the market: 2 single-use, 3 not labelled single-use (including the
markup record), 1 not stated, 6 records in all, so a share of 2 / 5 = 40%.
"""

import re

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import MARKUP_BRAND, MARKUP_COMPANY

pytestmark = pytest.mark.e2e

RANGE = ".records__range"
RECORDS = re.compile(r"/api/product-codes/[A-Z]{3}/records\?")


def open_code(page: Page, code: str) -> None:
    page.goto(f"/#{code}")
    expect(page.locator("h1")).to_contain_text(code)
    expect(page.locator(RANGE)).not_to_be_empty()


def test_overview_lists_every_code(page: Page, problems):
    page.goto("/")
    expect(page.locator(".row__code")).to_have_text(["AAA", "BBB", "CCC"])
    aaa = page.locator(".row", has=page.locator(".row__code", has_text="AAA"))
    expect(aaa.locator(".row__pct")).to_have_text("40%")
    expect(aaa).to_contain_text("6 records")
    expect(aaa.locator("svg.strip").first).to_have_attribute(
        "aria-label", re.compile("^About 40 in every 100")
    )
    ccc = page.locator(".row", has=page.locator(".row__code", has_text="CCC"))
    expect(ccc).to_contain_text("No products currently listed")
    expect(page.locator("#asof")).to_have_text("Data as of 1 January 2000")
    assert problems == []


def test_keyboard_opens_a_device_type(page: Page, problems):
    page.goto("/")
    expect(page.locator(".row")).to_have_count(3)
    for _ in range(40):
        page.keyboard.press("Tab")
        if page.evaluate("document.activeElement.matches('.srow[href=\"#AAA\"]')"):
            break
    else:
        pytest.fail("Tab never reached the AAA chart row")
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile("#AAA$"))
    expect(page.locator("h1")).to_be_focused()
    assert problems == []


def test_disclosures_keep_focus_when_closed(page: Page, problems):
    open_code(page, "AAA")
    brands = page.locator(".disclosure")
    brands.focus()
    page.keyboard.press("Enter")
    expect(brands).to_have_attribute("aria-expanded", "true")
    expect(page.locator(".table--brands tbody tr")).to_have_count(3)
    page.keyboard.press("Enter")
    expect(brands).to_have_attribute("aria-expanded", "false")
    expect(brands).to_be_focused()

    toggle = page.locator(".row-toggle").first
    toggle.focus()
    page.keyboard.press("Enter")
    expect(toggle).to_have_attribute("aria-expanded", "true")
    expect(page.locator(".record-detail").first).to_be_visible()
    page.keyboard.press("Enter")
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(toggle).to_be_focused()
    assert problems == []


def test_direct_link_opens_the_right_code(page: Page, problems):
    open_code(page, "BBB")
    expect(page.locator(".page-head__name")).to_have_text("Synthetic B")
    expect(page.locator("[data-code='BBB']")).to_have_attribute("aria-current", "page")
    assert problems == []


@pytest.mark.parametrize("hash_", ["#ZZZ", "#<script>", "#aaa"])
def test_unknown_addresses_show_the_overview(page: Page, problems, hash_):
    page.goto(f"/{hash_}")
    expect(page.locator("h1")).to_have_text("Which medical devices are made to be used once?")
    assert problems == []


def test_api_failure_shows_error_and_retry_recovers(page: Page):
    page.route("**/api/product-codes", lambda route: route.abort())
    page.goto("/")
    expect(page.locator(".notice--error")).to_contain_text("Could not reach the server")
    page.unroute("**/api/product-codes")
    page.get_by_role("button", name="Try again").click()
    expect(page.locator(".row")).to_have_count(3)


def test_records_error_stays_in_its_section(page: Page):
    open_code(page, "AAA")
    page.route(RECORDS, lambda route: route.fulfill(status=500, body="{}"))
    page.get_by_label("Label", exact=True).select_option("single_use")
    expect(page.locator(".records .notice--error")).to_contain_text("error 500")
    expect(page.locator(".headline__pct")).to_have_text("40%")
    page.unroute(RECORDS)
    page.locator(".records").get_by_role("button", name="Try again").click()
    expect(page.locator(RANGE)).to_have_text("Showing 1–2 of 2 records")


@pytest.mark.parametrize("path", ["/", "/#AAA", "/#method"])
def test_no_horizontal_scroll_at_360(page: Page, problems, path):
    page.set_viewport_size({"width": 360, "height": 800})
    page.goto(path)
    expect(page.locator("h1")).to_be_visible()
    page.wait_for_load_state("networkidle")
    width = page.evaluate(
        "[document.documentElement.scrollWidth, document.documentElement.clientWidth]"
    )
    assert width[0] <= width[1]
    assert problems == []


def test_records_filters_sort_and_tiles(page: Page, problems):
    open_code(page, "AAA")
    expect(page.locator(RANGE)).to_have_text("Showing 1–6 of 6 records")

    page.locator("button.tile--not_stated").click()
    expect(page.locator(RANGE)).to_have_text("Showing 1–1 of 1 record")
    expect(page.locator("button.tile--not_stated")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".records tbody .label")).to_have_text(["Not stated"])

    page.locator("button.tile--all").click()
    page.get_by_label("Search", exact=True).fill("synth y")
    expect(page.locator(RANGE)).to_have_text("Showing 1–2 of 2 records")
    page.get_by_role("button", name="Clear filters").first.click()
    expect(page.locator(RANGE)).to_have_text("Showing 1–6 of 6 records")

    page.get_by_role("button", name="Brand", exact=True).click()
    expect(page.locator("th[aria-sort='descending']")).to_have_text("Brand")
    page.locator(".crow", has_text="SYNTH Y").click()
    expect(page.locator(RANGE)).to_have_text("Showing 1–2 of 2 records")
    expect(page.locator(".chips")).to_contain_text("Company: SYNTH Y")
    assert problems == []


def test_untrusted_names_appear_as_text(page: Page, problems):
    open_code(page, "AAA")
    page.get_by_label("Search", exact=True).fill("onerror")
    expect(page.locator(RANGE)).to_have_text("Showing 1–1 of 1 record")
    expect(page.locator(".records tbody .col-brand")).to_have_text(MARKUP_BRAND)
    expect(page.locator(".records tbody .col-company")).to_have_text(MARKUP_COMPANY)
    page.locator(".crow", has_text="SYNTH <b>Q</b>").hover()
    expect(page.locator(".readout__name")).to_have_text(MARKUP_COMPANY)
    assert page.locator("main img, main b").count() == 0
    assert problems == []  # no alert dialog, no console error


def test_mobile_menu(page: Page, problems):
    page.set_viewport_size({"width": 360, "height": 800})
    page.goto("/")
    menu = page.get_by_role("button", name="Menu")
    expect(page.locator("#sidebar")).to_be_hidden()
    menu.click()
    expect(page.locator("#sidebar")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator("#sidebar")).to_be_hidden()
    expect(menu).to_be_focused()
    menu.click()
    page.locator("#sidebar").get_by_role("link", name=re.compile("^BBB")).click()
    expect(page.locator("h1")).to_contain_text("BBB")
    expect(page.locator("#sidebar")).to_be_hidden()
    assert problems == []


def test_no_security_policy_violations(page: Page, problems):
    for path in ["/", "/#AAA", "/#method"]:
        page.goto(path)
        page.wait_for_load_state("networkidle")
    assert problems == []


def test_comparison_chart_follows_filters_and_opens_codes(page: Page, problems):
    page.goto("/")
    # CCC has no products: it keeps its row, with no bar and no share.
    expect(page.locator(".srow__code")).to_have_text(["AAA", "BBB", "CCC"])
    aaa = page.locator(".srow", has_text="AAA")
    expect(aaa.locator(".srow__pct")).to_have_text("40%")
    expect(page.locator(".srow", has_text="CCC").locator(".srow__pct")).to_have_text("–")
    aaa.hover()
    expect(page.locator(".compare__readout")).to_contain_text("40% single-use, 6 records")
    page.get_by_role("button", name="Reprocessed").click()
    expect(page.locator(".srow__code")).to_have_text(["BBB"])
    page.locator(".srow", has_text="BBB").click()
    expect(page.locator("h1")).to_contain_text("BBB")
    assert problems == []


def test_families_without_a_drawing_show_no_broken_image(page: Page, problems):
    page.goto("/")
    expect(page.locator(".row")).to_have_count(3)
    broken = page.evaluate(
        "[...document.images].filter(i => i.complete && i.naturalWidth === 0).length"
    )
    assert broken == 0
    assert problems == []


def test_landing_keeps_details_folded_until_asked(page: Page, problems):
    page.goto("/")
    toggle = page.get_by_role("button", name=re.compile("^Every device type"))
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(page.locator("#details-list")).to_be_hidden()
    toggle.click()
    expect(page.locator("#details-list")).to_be_visible()
    expect(page.locator(".row__code")).to_have_text(["AAA", "BBB", "CCC"])
    page.locator(".row__link[href='#AAA']").click()
    expect(page.locator("h1")).to_contain_text("AAA")
    page.go_back()
    expect(page.locator("#details-list")).to_be_visible()  # remembered while browsing
    assert problems == []


def test_highlights_come_from_the_data(page: Page, problems):
    # SYNTHETIC data: every code has fewer than 30 records with a stated label, so all are
    # small groups. Highest and lowest share are then left out rather than shown from a
    # handful of records; only "Most records" remains.
    page.goto("/")
    facts = page.locator(".fact")
    expect(facts).to_have_count(1)
    expect(facts.first).to_contain_text("Most records")
    expect(facts.first).to_contain_text("AAA")
    expect(facts.first).to_contain_text("40% single-use")
    assert problems == []
