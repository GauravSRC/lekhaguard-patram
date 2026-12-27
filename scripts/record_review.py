"""Capture actual UI states at readable intervals for the edited walkthrough."""

import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

TMP = Path(__file__).resolve().parents[1] / ".local/edits"


def capture(base):
    TMP.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(
            viewport={"width": 1440, "height": 1000}, reduced_motion="reduce"
        )
        page.goto(base + "/demo")
        page.evaluate("document.fonts.ready")
        expect(page.locator(".quiet")).to_contain_text("Saved in tab", timeout=30000)

        def button(name):
            return page.get_by_role("button", name=name, exact=True)

        def frame(name):
            page.wait_for_timeout(200)
            page.screenshot(
                path=TMP / (name + ".png"), caret="hide", animations="disabled"
            )

        button("Show reread area").hover()
        frame("before")
        button("Show reread area").click()
        frame("after")
        button("Show page").click()
        button("Review value").click()
        amount = page.get_by_label("Reviewed value")
        expect(amount).to_have_value("9,892.05")
        amount.focus()
        frame("amount")
        amount.fill("9892.05")
        frame("changed")
        reason = page.get_by_placeholder("What did you check?")
        for i, phrase in enumerate(
            [
                "Checked",
                "Checked the grand",
                "Checked the grand total",
                "Checked the grand total on page 1.",
            ]
        ):
            reason.fill(phrase)
            frame("note" + str(i))
        button("Save review").hover()
        frame("save")
        button("Save review").click()
        for i in reversed(range(7)):
            page.locator(".row.data").nth(i).click()
            button("Review value").click()
            button("Verified against printed label").click()
            button("Save review").click()
        expect(page.locator(".summary")).to_contain_text("Ready to export")
        button("Export").click()
        frame("csv")
        button("JSON").hover()
        frame("switch")
        button("JSON").click()
        frame("json")
        button("Approve & download").hover()
        frame("approve")
        with page.expect_download() as download:
            button("Approve & download").click()
        assert download.value.suggested_filename.endswith(".json")
        browser.close()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--base", default="http://127.0.0.1:3124")
    capture(cli.parse_args().base)
