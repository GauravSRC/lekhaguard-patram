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
        return "Not measured. The Patram source gate returned HTTP 403. No model inference or calibration has run. The workspace shows engineering fixtures only."
    return "Target test, conditional on attempted cases. " + "  ".join(
        f"{r['arm']}  {r['correct']}/{r['accept']} correct accepted, {r['attempted']}/{r['planned']} attempted."
        for r in rows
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
        "The planned reader is Patram 1.5. A shared policy checks the visible label, value format and contradictions. It ranks unresolved critical fields and requests an overlapping image band without revealing the first answer. One extra call per page is the default. Conflicting values go to review. A missing answer triggers abstention.",
    )
    imagebox(c, out / "screenshots/flagged.png", 48, y - 290, 499, 290)
    y = text(
        48,
        y - 308,
        "Engineering fixture  /  Cash tendered is INR 17,000. The printed total is INR 16,520.",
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
    begin(2, "How we will test the policy")
    y = block(
        706,
        "The question",
        "At a shared ceiling on extra calls, do contextual re-reads improve accepted accuracy at useful coverage? Compare one pass, checks only, uniform re-reading, adaptive bands and calibration. Share first reads and report realized cost. Agreement can repeat the same mistake.",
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
        "A crop can miss the label, and an internally consistent invoice can still identify the wrong seller. Stress cases include erased totals, inconsistent pages, printed instructions and low contrast. No customer, handwriting or Hindi-document accuracy is established.",
    )
    y = block(
        y,
        "Next steps",
        "Review the gated implementation, run a CUDA and crop smoke test on Kaggle, lock calibration, then authorize final testing. Validate the evaluated configuration on free hosting before accepting uploads. Invite bookkeepers to test the review task on synthetic bills.",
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
            "Review supplier bills with the printed page in view. Export a corrected record with its revision history.",
            "workbench",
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
            "Check visible roles, formats and contradictions. Rank unresolved critical fields. Request a broad band without showing the first answer. Keep conflicting values visible.",
            None,
        ),
        (
            "Control",
            "Keep the original and the revision.",
            "A deliberate handoff",
            "Review or defer flagged fields. Recompute dependent checks after every edit. Require a fresh approval before CSV or JSON export.",
            "export",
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
            "Report risk alongside coverage.",
            "Results",
            evidence(),
            "evaluation",
        ),
        (
            "Next steps",
            "From fixture to verified model evidence.",
            "Open-weight feasibility",
            "Review the pinned source. Run two pages and a crop on Kaggle. Lock policy before testing. Check private uploads with two users and invite bookkeepers to try the sample.",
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
        write(48, 249, body, 16, muted, False, 315)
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
                    ("02", "Check context", "Page bands preserve nearby labels"),
                    ("03", "Decide", "Accept, review or abstain"),
                ],
                4: [
                    ("60", "Development sources", "Six layout families"),
                    ("30", "Calibration sources", "Three separate layouts"),
                    ("30", "Test sources", "Three held-out layouts"),
                ],
                6: [
                    ("01", "Demo", "Engineering fixtures available"),
                    ("02", "Kaggle", "Waiting for model access"),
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
