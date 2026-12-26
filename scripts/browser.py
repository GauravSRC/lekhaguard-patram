"""Exercise only the actual published fixture UI. No mocked inference."""

import json
import subprocess
from argparse import ArgumentParser
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def run(base, record=False):
    root = Path("submission/screenshots")
    root.mkdir(exist_ok=True, parents=True)
    evidence = json.loads(
        Path("apps/web/app/generated/reports.json").read_text(encoding="utf8")
    )
    recordings = len(evidence["recordings"])
    size = dict(width=1440, height=1000)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for mobile in (False, True):
            capture = record and not mobile
            context = browser.new_context(
                viewport=dict(width=390, height=844) if mobile else size,
                reduced_motion="reduce" if mobile else "no-preference",
                **(
                    dict(record_video_dir=".local/video", record_video_size=size)
                    if capture
                    else {}
                ),
            )
            page = context.new_page()
            page.set_default_timeout(12000)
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
                page.locator(".option").nth(index + recordings).click()
                wait()

            if recordings:
                expect(page.locator(".fixture")).to_contain_text("Recorded Patram")
                wait()
                shot("recorded")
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
            if evidence["manifest"]:
                expect(page.locator(".run-note").first).to_contain_text(
                    evidence["manifest"]["repo_ref"][:10]
                )
            else:
                expect(page.locator(".comparison")).to_contain_text("Not measured")
                expect(page.locator(".run-note")).to_contain_text(
                    "structured reading blocked"
                )
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            wait()
            shot("evaluation")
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
                        "submission/review-preview.mp4",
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
