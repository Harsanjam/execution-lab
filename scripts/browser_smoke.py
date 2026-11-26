"""Browser integration checks for the running HTTP service. Used in CI."""

import csv
import io
from playwright.sync_api import expect, sync_playwright


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto("http://127.0.0.1:8000")
        replay = page.get_by_role("region", name="Order replay")
        replay.get_by_role("combobox", name="Market conditions").select_option("shock")
        page.get_by_label("Order side").select_option("sell")
        page.get_by_label("Parent order").select_option("24000")
        page.get_by_label("Market seed").select_option("91002")
        expect(page.locator("#cost-caption")).to_contain_text("24,000")
        page.get_by_role("button", name="TWAP", exact=True).click()
        page.get_by_role("slider", name="Inspect decision").press("End")
        expect(page.locator("#child-size")).to_have_text("2,000")
        page.locator("details.ledger summary").click()
        expect(page.locator("#ledger tr")).to_have_count(12)
        with page.expect_download() as capture:
            page.get_by_role("button", name="Export fills").click()
        rows = list(csv.DictReader(io.StringIO(capture.value.path().read_text())))
        assert len(rows) == 48
        assert sum(int(r["child_shares"]) for r in rows if r["strategy"] == "learned") == 24000
        page.get_by_role("link", name="Benchmark", exact=True).click()
        page.locator("#bench-regime").select_option("thin")
        expect(page.locator("#finding")).to_contain_text("more expensive")
        page.get_by_role("link", name="Method", exact=True).click()
        expect(page.get_by_role("heading", name="Research method")).to_be_visible()
        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_role("link", name="Replay", exact=True).click()
        expect(replay).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    main()
