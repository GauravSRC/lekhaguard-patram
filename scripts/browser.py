"""Check source fidelity, human edits, exports, fixtures and evaluation on the published UI."""

import csv
import json
import subprocess
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def run(base, record=False):
    root = Path("submission/screenshots")
    root.mkdir(exist_ok=True, parents=True)
    evidence = json.loads(
        Path("apps/web/app/generated/reports.json").read_text(encoding="utf8")
    )
    recordings = len(evidence["recordings"])
    development = json.loads(
        Path("apps/web/app/generated/development.json").read_bytes()
    )
    # Review test input only. Neither the reader nor website receives the reference labels.
    example = next(
        x
        for x in json.loads(Path("configs/expected_splits.json").read_bytes())
        if development["id"] == "smoke-" + x["id"] and x["split"] == "development"
    )
    size = {"width": 1440, "height": 1000}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for mobile in (False, True):
            capture = record and not mobile
            context = browser.new_context(
                viewport={"width": 390, "height": 844} if mobile else size,
                reduced_motion="reduce" if mobile else "no-preference",
                **(
                    {"record_video_dir": ".local/video", "record_video_size": size}
                    if capture
                    else {}
                ),
            )
            page = context.new_page()
            page.set_default_timeout(45000)
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(base + "/demo", wait_until="domcontentloaded", timeout=60000)
            expect(page.locator(".quiet")).to_contain_text(
                "Saved in tab", timeout=45000
            )
            page.evaluate("document.fonts.ready")

            def wait():
                page.wait_for_timeout(2700 if capture else 180)

            def shot(name):
                if capture:
                    page.screenshot(path=str(root / (name + ".png")), full_page=True)

            def button(name):
                return page.get_by_role("button", name=name, exact=True)

            def click(name):
                button(name).click()

            def inbox(index):
                click("Inbox")
                page.locator(".option").nth(index + recordings + 1).click()
                wait()

            if recordings:
                expect(page.locator(".fixture")).to_contain_text("Recorded Patram")
                wait()
                actual = evidence["recordings"][0]
                machine = actual["result"]
                expect(page.locator(".sheet img")).to_have_class("")
                expect(page.locator(".sheet img")).to_have_attribute(
                    "src", actual["images"][0]
                )
                page.wait_for_function(
                    "document.querySelector('.sheet img')?.naturalWidth > 0"
                )
                source = page.request.get(base + actual["images"][0]).body()
                assert (
                    sha256(source).hexdigest() + ".png"
                    == Path(actual["images"][0]).name
                )
                expect(page.locator(".summary")).to_contain_text("4 required")
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                expect(page.locator(".evidence")).to_contain_text("9,892.05")
                if mobile and record:
                    page.screenshot(path=str(root / "mobile.png"), full_page=True)
                shot("recorded")
                click("Show reread area")
                image = page.locator(".sheet img")
                expect(image).to_have_class("")
                assert image.evaluate("im=>im.style.clipPath.startsWith('inset(')")
                wait()
                shot("recorded-region")
                click("Show page")
                click("Saved in tab")
                expect(page.locator("dialog")).to_contain_text("22, 51, 979, 1227")
                expect(page.locator("dialog")).to_contain_text("Chosen source")
                wait()
                shot("recorded-reads")
                page.keyboard.press("Escape")
                click("Export")
                expect(page.locator("dialog")).to_contain_text("Resolve")
                wait()
                shot("pending")
                page.keyboard.press("Escape")
                for i, f in reversed(list(enumerate(machine["fields"]))):
                    assert f["status"] == "review" and f["raw"]
                    page.locator(".row.data").nth(i).click()
                    click("Review value")
                    expect(page.get_by_label("Reviewed value")).to_have_value(f["raw"])
                    if i == 7:
                        page.get_by_label("Reviewed value").fill(
                            f["raw"].replace(",", "")
                        )
                        page.get_by_placeholder("What did you check?").fill(
                            "Checked grand total on page 1. Removed the grouping comma."
                        )
                        wait()
                        shot("recorded-edit")
                    else:
                        click("Verified against printed label")
                    click("Save review")
                    expect(page.locator(".row.data").nth(i)).to_contain_text("Reviewed")
                expect(page.locator(".summary")).to_contain_text("Ready to export")
                if capture:
                    page.wait_for_timeout(3600)
                shot("confirmed")
                click("Export")
                wait()
                shot("recorded-export")
                with page.expect_download() as export:
                    click("Approve & download")
                exported = list(
                    csv.DictReader(
                        export.value.path().read_text(encoding="utf8").splitlines()
                    )
                )
                assert (
                    exported[-1]["original"] == "9,892.05"
                    and exported[-1]["value"] == "9892.05"
                )
                click("Export")
                click("JSON")
                with page.expect_download() as signed:
                    click("Download")
                snapshot = json.loads(signed.value.path().read_bytes())
                assert (
                    snapshot["machine"] == machine
                    and snapshot["approved"] == 8
                    and snapshot["history"][0]["action"] == "correct"
                )
                click("Export")
                click("CSV")
                page.keyboard.press("Escape")
                click("Inbox")
                page.locator(".option").nth(recordings).click()
            expect(page.locator(".fixture")).to_contain_text("Recorded smoke")
            expect(page.locator(".summary")).to_contain_text("4 required")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            image = page.locator(".sheet img")
            expect(image).to_have_attribute("src", development["images"][0])
            pixels = page.request.get(base + development["images"][0]).body()
            assert (
                sha256(pixels).hexdigest() + ".png"
                == Path(development["images"][0]).name
            )
            expect(image).to_have_class("")
            rows = page.locator(".row.data")
            expect(rows).to_have_count(8)
            for i, field in enumerate(development["result"]["fields"]):
                assert field["status"] == "abstain" and field["raw"] is None
                expect(rows.nth(i)).to_contain_text("Abstain")
                expect(rows.nth(i).locator("strong")).to_have_text("—")
            wait()
            shot("recorded-smoke")
            if mobile and record and not recordings:
                page.screenshot(path=str(root / "mobile.png"), full_page=True)
            click("Export")
            expect(page.locator("dialog")).to_contain_text("Resolve")
            page.keyboard.press("Escape")
            rows.last.click()
            click("Show reread area")
            expect(image).to_have_class("")
            assert image.evaluate("im=>im.style.clipPath.startsWith('inset(')")
            wait()
            shot("reread")
            click("Show page")
            click("Saved in tab")
            expect(page.locator("dialog")).to_contain_text("22, 51, 979, 1227")
            page.keyboard.press("Escape")
            for i, field in reversed(list(enumerate(development["result"]["fields"]))):
                rows.nth(i).click()
                click("Review value")
                page.get_by_label("Reviewed value").fill(example["gold"][field["key"]])
                if mobile and i == 0:
                    page.get_by_placeholder("What did you check?").fill("=1+2")
                else:
                    click("Verified against printed label")
                if i == 7:
                    wait()
                    shot("manual-review")
                click("Save review")
                expect(rows.nth(i)).to_contain_text("Reviewed")
            expect(page.locator(".summary")).to_contain_text("Ready to export")
            wait()
            shot("human")
            click("Export")
            with page.expect_download() as csv_export:
                click("Approve & download")
            table = list(
                csv.DictReader(
                    csv_export.value.path().read_text(encoding="utf8").splitlines()
                )
            )
            assert len(table) == 8 and all(
                item["original"] == ""
                and item["status"] == "abstain"
                and item["human_action"] == "correct"
                for item in table
            )
            if mobile:
                assert table[0]["review"] == "'=1+2"
            click("Export")
            click("JSON")
            with page.expect_download() as original:
                click("Download")
            recorded = json.loads(original.value.path().read_text(encoding="utf8"))
            assert recorded["machine"] == development["result"]
            assert len(recorded["history"]) == recorded["approved"] == 8
            assert all(
                x["sourceVersion"] == recorded["machine"]["provenance"]["run_id"]
                for x in recorded["history"]
            )
            assert recorded["arithmetic"] == "pass"
            wait()
            inbox(0)

            assert page.locator(".paper").bounding_box()["width"] > 250
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if mobile and record:
                page.screenshot(path=".local/mobile.png", full_page=True)
            expect(page.locator(".fixture")).to_contain_text("Engineering fixture")
            wait()
            inbox(1)
            expect(page.locator(".summary")).to_contain_text("Ready to export")
            shot("workbench")
            wait()
            inbox(0)
            shot("flagged")
            wait()
            click("Review 1")
            wait()
            click("Review value")
            wait()
            click("16520.00")
            click("Verified against printed label")
            wait()
            click("Save review")
            expect(page.locator(".summary")).to_contain_text("Amounts balance")
            wait()
            click("Export")
            click("CSV")
            wait()
            shot("export")
            with page.expect_download() as saved:
                click("Approve & download")
            assert "16520.00" in saved.value.path().read_text()
            wait()
            click("Export")
            click("JSON")
            with page.expect_download() as raw:
                click("Download")
            data = json.loads(raw.value.path().read_text())
            assert data["machine"]["fields"][-1]["raw"] == "17000.00"
            assert data["history"][0]["value"] == "16520.00"
            wait()
            inbox(2)
            click("Export")
            expect(page.locator("dialog")).to_contain_text("Resolve")
            page.keyboard.press("Escape")
            wait()
            click("Upload")
            expect(page.locator("dialog")).to_contain_text("unavailable")
            with page.expect_download() as sample:
                page.get_by_role("link", name="Download a fictional invoice").click()
            assert (
                sample.value.path().read_bytes()
                == Path("apps/web/public/sample-invoice.png").read_bytes()
            )
            wait()
            page.keyboard.press("Escape")
            page.get_by_role("link", name="Evaluation").click()
            expect(
                page.get_by_role("heading", name="Evaluation", exact=True)
            ).to_be_visible()
            proof = page.request.get(base + "/evidence/development-smoke.json").json()
            assert proof["examples"][0]["reads"] == recorded["machine"]["reads"]
            if evidence["manifest"]:
                expect(page.locator(".run-note").first).to_contain_text(
                    evidence["manifest"]["repo_ref"][:10]
                )
            else:
                expect(page.locator(".comparison")).to_contain_text("Not measured")
                expect(page.locator(".run-note")).to_contain_text(
                    "3 responses parsed, 0 of 11 observations usable"
                )
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            wait()
            shot("evaluation")
            if recordings:
                page.get_by_label("Split").select_option("development")
                expect(page.locator(".insight")).to_contain_text("898 / 900")
                expect(page.locator(".comparison")).to_contain_text("898 / 955")
                click("CORD v2")
                expect(page.locator(".comparison")).to_contain_text("39 / 39")
                expect(page.locator(".costbar").nth(3)).to_contain_text("63")
                wait()
                shot("receipts")
                if evidence["manifest"]["test"] == "unrun":
                    page.get_by_label("Split").select_option("test")
                    expect(page.locator(".comparison")).to_contain_text("Not measured")
                page.get_by_label("Split").select_option("development")
                click("Synthetic invoices")
            wait()
            if mobile:
                page.locator(".top .tools button").first.click()
                expect(page.locator("h1")).to_have_text("मूल्यांकन")
                page.get_by_title("थीम").click()
                expect(page.locator("html")).to_have_attribute("data-theme", "dark")
            assert not errors, errors
            video = page.video
            context.close()
            if capture:
                import imageio_ffmpeg

                subprocess.run(
                    [
                        imageio_ffmpeg.get_ffmpeg_exe(),
                        "-loglevel",
                        "error",
                        "-y",
                        "-i",
                        str(video.path()),
                        "-pix_fmt",
                        "yuv420p",
                        "-c:v",
                        "libx264",
                        "-crf",
                        "19",
                        "-movflags",
                        "+faststart",
                        ".local/review-capture.mp4",
                    ],
                    check=True,
                )
            print("mobile + reduced motion" if mobile else "desktop", "passed")
        browser.close()


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--base", default="http://127.0.0.1:3124")
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    run(args.base, args.record)
