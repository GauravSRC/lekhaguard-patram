"""Regenerate the two-page brief and editable pitch from the website's verified data."""

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Pt
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
out = ROOT / "submission"
stats = json.loads(
    (ROOT / "apps/web/app/generated/reports.json").read_text(encoding="utf8")
)
pilot = json.loads(
    (ROOT / "apps/web/app/generated/preflight.json").read_text(encoding="utf8")
)
measured = bool(stats.get("manifest"))


def failure():
    if not measured:
        return "The earlier reader failed structured validation on four calls. The next reader parsed all three responses but marked every field unclear. The saved records cannot establish why."
    bad = [r for r in stats["failures"] if r["split"] == "test" and r["arm"] == "B4"]
    if not bad:
        return "No B4 failure example was recorded in the test slices. Precision is still limited by source count."
    x = bad[0]
    return f"B4 example {x['id']} ({x['stress']}) recorded {x['error']} on {x.get('field', 'the read')}. See the failure table for all cases."


repo = "github.com/GauravSRC/lekhaguard-patram"
url = "lekhaguard-patram.vercel.app/demo"
ink = "142B3B"
teal = "007468"
pale = "E3F3ED"
muted = "475D6C"
paper = "F6F8F7"
gold = "8A4A11"
white = "FFFFFF"


def color(s):
    return HexColor("#" + s)


def evidence():
    rows = [
        r
        for r in stats["slices"]
        if r["domain"] == "invoice"
        and r["split"] == "test"
        and r["slice"] == "all"
        and r["attempted"]
    ]
    if not rows:
        return (
            f"One {pilot['device']}, NF4 / FP16. All {pilot['parsed']} responses parsed. "
            f"Usable fields 0/{pilot['ambiguous']} across invoice, crop and receipt. Benchmark attempts {pilot['benchmark_attempts']}/{pilot['planned']}. "
            "Accuracy, coverage and comparative cost remain unmeasured."
        )
    parts = [f"{r['arm']} {r['correct']}/{r['accept']}" for r in rows]
    return (
        "Held-out invoices, correct / accepted. "
        + "   ".join(parts)
        + f". B4 attempted {rows[-1]['attempted']}/{rows[-1]['planned']}. B0 / B4 calls {rows[0]['calls']} / {rows[-1]['calls']}. "
        "Zero accepted gives undefined accuracy."
    )


def imagebox(c, path, x, y, w, h):
    pic = ImageReader(str(path))
    a, b = pic.getSize()
    scale = min(w / a, h / b)
    c.drawImage(
        pic,
        x + (w - scale * a) / 2,
        y + (h - scale * b) / 2,
        width=scale * a,
        height=scale * b,
    )


def brief():
    c = Canvas(str(out / "writeup.pdf"), pagesize=A4)
    w, h = A4
    c.setTitle("LekhaGuard | Track 3, Zero silent errors")

    def text(x, y, content, size=11, shade=ink, bold=False, width=490):
        face = "Helvetica-Bold" if bold else "Helvetica"
        c.setFont(face, size)
        c.setFillColor(color(shade))
        for s in simpleSplit(content, face, size, width):
            c.drawString(x, y, s)
            y -= size * 1.4
        return y

    def begin(n, heading):
        c.setFillColor(color(teal))
        c.rect(0, h - 9, w, 9, fill=1, stroke=0)
        text(
            48,
            h - 51,
            "LEKHAGUARD    /    PATRAM INNOVISION    /    TRACK 3",
            10,
            teal,
            True,
        )
        text(48, h - 94, heading, 25, ink, True)
        text(48, 32, repo, 9, muted)
        text(w - 80, 32, str(n) + " / 2", 9, muted)

    def block(y, name, body):
        y = text(48, y, name, 14, teal, True)
        return text(48, y - 3, body, 11, muted) - 14

    begin(1, "A safer purchase-bill review")
    y = block(
        706,
        "The amount a bookkeeper needs",
        "A wholesaler's accounts assistant must distinguish a supplier invoice from a quotation, the seller from the buyer and the total from cash tendered. One copied amount can look entirely plausible. LekhaGuard keeps the printed source available through export.",
    )
    y = block(
        y,
        "A bounded second look",
        "Patram 1.5 reads pixels. The policy checks printed roles, formats and conflicting candidates. One extra read can target unresolved fields, trimming blank margins when possible. Conflicts stay visible. A recovered value needs separate calibration support before automatic acceptance.",
    )
    imagebox(c, out / "screenshots/recorded-smoke.png", 48, y - 290, 499, 290)
    y = text(
        48,
        y - 308,
        "Kaggle development invoice  /  Patram abstained. All eight fields need a human check.",
        10,
        gold,
        True,
    )
    y = block(
        y - 15,
        "What gets exported",
        "The reviewer checks the label, records a reason and approves a CSV or JSON snapshot. An edit clears approval. Arithmetic is checked separately and never replaces the printed total. Human corrections are excluded from automatic scores.",
    )
    assert y > 34
    c.showPage()
    begin(2, "Evidence and limits")
    y = block(
        706,
        "The question",
        "At a shared ceiling on extra calls, do contextual re-reads improve accepted accuracy at useful coverage? Compare one pass, checks only, uniform re-reading, targeted rereading and calibration. Share first reads and report realized cost. Agreement can repeat the same mistake.",
    )
    c.setFillColor(color(pale))
    c.roundRect(48, y - 93, 499, 98, 8, fill=1, stroke=0)
    text(63, y - 18, "EVALUATION STATUS", 10, teal, True)
    text(63, y - 38, evidence(), 10, ink, True, 469)
    y = block(
        y - 121,
        "Predeclared data",
        "120 fictional invoices across twelve layouts, each with one paired stress case. Layouts and vendors are disjoint across 60/30/30 development, calibration and test sources. CORD v2 adds 40/40/100 Indonesian receipts, scoring only annotated amounts. It is a transfer check. Source counts exclude paired variants.",
    )
    y = block(
        y,
        "What counts as an error",
        "Score wrong accepted answers, unsupported guesses, review and abstention, accepted coverage, required-field correctness and business-check outcomes. Count failed and unattempted cases separately. Bootstrap whole source groups. Even zero observed mistakes would leave uncertainty on 30 test sources and three layouts.",
    )
    y = block(
        y,
        "Failure modes and limits",
        failure()
        + " No customer, handwriting or Hindi-document accuracy is established.",
    )
    y = block(
        y,
        "Next steps",
        (
            "Validate the selected policy on the serving hardware and test a new approved sample before opening live uploads."
            if measured
            else "Compare greedy and constrained decoding on three layouts and a blank. Require useful invoice, crop and receipt reads before calibration and a locked test. Live uploads remain disabled."
        ),
    )
    y = text(48, y, "Workspace   " + url, 10, teal, True)
    text(
        48,
        y - 6,
        "CORD v2  /  NAVER CLOVA, Park et al.  /  CC BY 4.0  /  Full attribution in docs/data_card.md",
        9,
        muted,
    )
    assert y > 65
    c.save()


def pitch():
    prs = Presentation()
    w, h = 960, 540
    prs.slide_width = Pt(w)
    prs.slide_height = Pt(h)
    pdf = Canvas(str(out / "pitch.pdf"), pagesize=(w, h))
    pdf.setTitle("LekhaGuard | Evidence-first purchase review")

    def rect(x, y, a, b, shade):
        pdf.setFillColor(color(shade))
        pdf.rect(x, h - y - b, a, b, fill=1, stroke=0)
        s = page.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(x), Pt(y), Pt(a), Pt(b))
        s.fill.solid()
        s.fill.fore_color.rgb = RGBColor.from_string(shade)
        s.line.fill.background()

    def write(x, y, value, size, shade=ink, bold=False, width=820):
        face = "Helvetica-Bold" if bold else "Helvetica"
        lines = simpleSplit(value, face, size, width * 0.96)
        pdf.setFont(face, size)
        pdf.setFillColor(color(shade))
        for i, s in enumerate(lines):
            pdf.drawString(x, h - y - size - i * size * 1.35, s)
        shape = page.shapes.add_textbox(
            Pt(x), Pt(y), Pt(width), Pt(1.4 * size * len(lines))
        )
        tf = shape.text_frame
        tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
        tf.word_wrap = False
        tf.text = "\n".join(lines)
        for p in tf.paragraphs:
            p.space_after = Pt(0)
            p.line_spacing = Pt(size * 1.35)
            p.font.name = "Arial"
            p.font.bold = bold
            p.font.size = Pt(size)
            p.font.color.rgb = RGBColor.from_string(shade)
        return y + len(lines) * size * 1.35

    slides = [
        (
            "Purchase review",
            "Check the label before copying the amount.",
            "LekhaGuard",
            "A wholesaler needs the actual invoice total. When Patram abstains, a bookkeeper can compare the source and record a correction.",
            "recorded" if stats["recordings"] else "recorded-smoke",
        ),
        (
            "The user",
            "A plausible number can still be wrong.",
            "Cash or total?",
            "In this fixture a bookkeeper sees INR 17,000 in cash and INR 16,520 as the total. Copying the larger amount would overstate the bill by INR 480.",
            "flagged",
        ),
        (
            "Method",
            "Spend a second read where it may help.",
            "One extra call per page",
            "Check the printed role and format. Ask about unresolved fields without showing the first answer. Trim blank margins when safe. Keep contradictory values visible.",
            None,
        ),
        (
            "Control",
            "Keep the original and the revision.",
            "A deliberate handoff",
            "Here a reviewer enters all eight values from the fictional invoice. Each edit clears approval. The export retains the original abstentions and a separate human history.",
            "human",
        ),
        (
            "Experiment",
            "Compare methods on the same documents.",
            "420 planned cases",
            "120 fictional source bills, 120 paired stress variants and 180 CORD receipts. Hold out three invoice layouts. Score annotation support by domain and resample whole sources.",
            None,
        ),
        (
            "Evidence",
            "Measure accepted errors and coverage."
            if measured
            else "Valid JSON, no usable field values.",
            "Results",
            evidence(),
            "evaluation",
        ),
        (
            "Next steps",
            "What remains to be verified",
            "Release checks",
            failure()
            if measured
            else "The older reader failed structured validation. Compare the compact reader with and without a grammar on development images and a blank before testing. A small pilot cannot guarantee zero errors.",
            None,
        ),
    ]
    for i, (tag, title, sub, body, image) in enumerate(slides):
        page = prs.slides.add_slide(prs.slide_layouts[6])
        rect(0, 0, w, h, paper)
        rect(0, 0, 12, h, teal)
        write(
            48,
            32,
            "LEKHAGUARD     /     TRACK 3     /     " + tag.upper(),
            12,
            teal,
            True,
        )
        write(48, 75, title, 32, ink, True, 895)
        write(48, 187, sub, 23, teal, True, 328)
        bottom = write(48, 249, body, 16, muted, False, 315)
        if bottom > 490:
            raise ValueError(f"Slide {i + 1} text overflow")
        if image:
            path = out / ("screenshots/" + image + ".png")
            a, b = ImageReader(str(path)).getSize()
            scale = min(494 / a, 341 / b)
            imagebox(pdf, path, 398, h - 141 - 341, 494, 341)
            page.shapes.add_picture(
                str(path),
                Pt(398 + (494 - a * scale) / 2),
                Pt(141 + (341 - b * scale) / 2),
                Pt(a * scale),
                Pt(b * scale),
            )
        else:
            items = {
                2: [
                    ("01", "Read page", "Patram 1.5 only"),
                    ("02", "Check context", "Trim margins or keep the full page"),
                    ("03", "Decide", "Accept, review or abstain"),
                ],
                4: [
                    ("60", "Development sources", "Six layout families"),
                    ("30", "Calibration sources", "Three separate layouts"),
                    ("30", "Test sources", "Three held-out layouts"),
                ],
                6: [
                    (
                        "01",
                        "Demo",
                        "Recorded examples"
                        if measured
                        else "Recorded abstention and labeled fixtures",
                    ),
                    (
                        "02",
                        "Kaggle",
                        "Locked evaluation imported"
                        if measured
                        else "New reader awaits controlled GPU run.",
                    ),
                    ("03", "Live uploads", "Disabled pending validation"),
                ],
            }[i]
            for j, (num, item, line) in enumerate(items):
                y = 160 + j * 103
                rect(412, y, 475, 89, pale)
                write(431, y + 19, num, 30, teal, True, 67)
                write(510, y + 15, item, 18, ink, True, 360)
                write(510, y + 45, line, 14, muted, False, 365)
        write(48, 504, url, 11, muted)
        write(854, 504, f"{i + 1}  /  7", 11, teal, True, 70)
        pdf.showPage()
    pdf.save()
    prs.save(out / "pitch.pptx")


if __name__ == "__main__":
    brief()
    pitch()
