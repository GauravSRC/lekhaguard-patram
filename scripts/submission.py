"""Editable shapes, vector charts and a PDF companion from the verified pre-test evidence."""

import json
from pathlib import Path

from matplotlib import get_data_path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Pt
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "submission"
SITE = "https://lekhaguard-patram.vercel.app"
GIT = "https://github.com/GauravSRC/lekhaguard-patram"
REPORT = json.loads((ROOT / "apps/web/app/generated/reports.json").read_bytes())
INFO = REPORT["manifest"]
META = json.loads((ROOT / "evidence/pilot.json").read_bytes())
RUN = META["experiment"]["experiment_fingerprint"]
PIN = META["experiment"]["repo_ref"]
assert (
    INFO["experiment_fingerprint"] == RUN
    and INFO["repo_ref"] == PIN
    and INFO["test"] == "unrun"
), "Re-author the results pages for the held-out return"


def row(domain, arm, split="development"):
    return next(
        r
        for r in REPORT["slices"]
        if (r["arm"], r["slice"], r["domain"], r["split"])
        == (f"B{arm}", "all", domain, split)
    )


I = [row("invoice", i) for i in range(5)]
C = [row("receipt", i) for i in range(5)]
assert (
    I[0]["extracted"],
    I[0]["supported"],
    I[0]["false_accept"],
    I[3]["accept"],
    C[3]["calls"],
) == (898, 900, 55, 1, 63)
for name, windows, alt in [
    ("Body", "segoeui.ttf", "DejaVuSans.ttf"),
    ("Bold", "segoeuib.ttf", "DejaVuSans-Bold.ttf"),
]:
    path = Path("C:/Windows/Fonts") / windows
    if not path.exists():
        path = Path(get_data_path()) / "fonts/ttf" / alt
    pdfmetrics.registerFont(TTFont(name, str(path)))
NAVY = "0A2336"
N2 = "12374A"
INK = "122F40"
TEAL = "006D63"
MINT = "6AE6CA"
PAPER = "F5F8F7"
WHITE = "FFFFFF"
GRAY = "446175"
SOFT = "B8D1DC"
LINE = "D5E2E3"
SEA = "DBF3EC"
GOLD = "FFBF70"
RUST = "A34421"
SAND = "FFEAD6"
SLATE = "66889A"
BLUE = "275576"


def color(c):
    return HexColor("#" + c)


def rgb(c):
    return RGBColor.from_string(c)


class Art:
    def __init__(self, name, w=960, h=540, editable=False):
        self.w, self.h = w, h
        self.pdf = Canvas(
            str(name.with_suffix(".pdf")), pagesize=(w, h), pageCompression=1
        )
        self.pdf.setTitle("LekhaGuard  /  Purchase invoice review")
        self.pdf.setAuthor("LekhaGuard")
        self.name = name
        self.prs = Presentation() if editable else None
        if editable:
            self.prs.slide_width, self.prs.slide_height = Pt(w), Pt(h)
        self.num = 0

    def page(self, bg=PAPER):
        if self.num:
            self.pdf.showPage()
        self.num += 1
        self.dark = bg == NAVY
        self.slide = (
            self.prs.slides.add_slide(self.prs.slide_layouts[6]) if self.prs else None
        )
        self.box(0, 0, self.w, self.h, bg)

    def box(self, x, y, w, h, c, rounding=0):
        assert 0 <= x <= x + w <= self.w + 0.1 and 0 <= y <= y + h <= self.h + 0.1, (
            self.num,
            x,
            y,
            w,
            h,
        )
        self.pdf.setFillColor(color(c))
        self.pdf.roundRect(x, self.h - y - h, w, h, rounding, fill=1, stroke=0)
        if self.slide is not None:
            sh = self.slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE if rounding else MSO_SHAPE.RECTANGLE,
                Pt(x),
                Pt(y),
                Pt(w),
                Pt(h),
            )
            if rounding:
                sh.adjustments[0] = rounding / min(w, h)
            sh.fill.solid()
            sh.fill.fore_color.rgb = rgb(c)
            sh.line.fill.background()
            sh.shadow.inherit = False

    def text(
        self, x, y, text, size=15, c=None, b=False, w=None, leading=1.29, link=None
    ):
        font = "Bold" if b else "Body"
        c = c or (WHITE if self.dark else INK)
        width = w or self.w - x - 15
        lines = []
        for part in str(text).splitlines():
            lines.extend(simpleSplit(part, font, size, width * 0.985))
        h = len(lines) * size * leading
        assert y + h <= self.h + 2 and x + width <= self.w + 0.1, (
            self.num,
            text,
            y + h,
        )
        pdf = self.pdf
        pdf.setFont(font, size)
        pdf.setFillColor(color(c))
        for i, line in enumerate(lines):
            base = self.h - y - size * (0.96 + i * leading)
            pdf.drawString(x, base, line)
            if link:
                pdf.linkURL(
                    link,
                    (
                        x,
                        base - 3,
                        x + pdfmetrics.stringWidth(line, font, size),
                        base + size,
                    ),
                    relative=0,
                    thickness=0,
                )
        if self.slide is not None:
            sh = self.slide.shapes.add_textbox(Pt(x), Pt(y), Pt(width), Pt(h + 1))
            tf = sh.text_frame
            tf.word_wrap = False
            tf.auto_size = None
            tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
            tf.text = "\n".join(lines)
            for p in tf.paragraphs:
                p.space_before = p.space_after = Pt(0)
                p.line_spacing = Pt(size * leading)
                p.font.name = "Segoe UI"
                p.font.size = Pt(size)
                p.font.bold = b
                p.font.color.rgb = rgb(c)
            if link:
                # PowerPoint overrides run colors on text links. Link the shape so
                # light text on the navy slides also stays readable after a visit.
                sh.click_action.hyperlink.address = link
        return y + h

    def image(self, name, x, y, w, h):
        path = OUT / "screenshots" / (name + ".png")
        a, b = ImageReader(str(path)).getSize()
        f = min(w / a, h / b)
        ww, hh = a * f, b * f
        left, top = x + (w - ww) / 2, y + (h - hh) / 2
        self.pdf.drawImage(str(path), left, self.h - top - hh, ww, hh)
        if self.slide is not None:
            self.slide.shapes.add_picture(str(path), Pt(left), Pt(top), Pt(ww), Pt(hh))

    def end(self):
        self.pdf.save()
        if self.prs:
            self.prs.save(self.name.with_suffix(".pptx"))


def mark(d, x, y, dark=False):
    d.box(x, y, 25, 27, MINT if dark else TEAL, 5)
    for i, length in enumerate([13, 9, 12]):
        d.box(x + 6, y + 6 + i * 6, length, 2, NAVY if dark else WHITE)
    d.text(x + 34, y + 1, "LekhaGuard", 18, WHITE if dark else NAVY, True, 150)


def head(d, section, title, subtitle, dark=False):
    d.page(NAVY if dark else PAPER)
    mark(d, 44, 23, dark)
    d.text(688, 29, section.upper(), 11, MINT if dark else TEAL, True, 228)
    d.box(44, 65, 872, 1, N2 if dark else LINE)
    d.text(44, 78, title, 30, None, True, 888)
    d.text(44, 126, subtitle, 15, SOFT if dark else GRAY, False, 875)
    d.box(44, 494, 872, 1, N2 if dark else LINE)
    d.text(
        44,
        505,
        "PATRAM INNOVISION     /     TRACK 3     •     ZERO SILENT ERRORS",
        10,
        SOFT if dark else GRAY,
        True,
        415,
    )
    d.text(
        534,
        504,
        "lekhaguard-patram.vercel.app/demo",
        11,
        MINT if dark else TEAL,
        True,
        302,
        link=SITE + "/demo",
    )
    d.text(871, 504, f"0{d.num} / 07", 11, SOFT if dark else INK, True, 65)


def flow(d, x, y, w, scale=1, focus=2):
    labels = [
        ("01", "Read", "Patram 1.5 reads the page pixels."),
        ("02", "Check", "Check role, format and conflicting values."),
        ("03", "Reread", "Ask once about all uncertain fields."),
        ("04", "Decide", "Accept, request review or abstain."),
    ]
    span = (w - 3 * 26 * scale) / 4
    for i, (n, key, body) in enumerate(labels):
        left = x + i * (span + 26 * scale)
        d.box(left, y, span, 142 * scale, TEAL if i == focus else PAPER, 9 * scale)
        d.text(
            left + 14 * scale,
            y + 13 * scale,
            n,
            12 * scale,
            MINT if i == focus else TEAL,
            True,
        )
        d.text(
            left + 14 * scale,
            y + 37 * scale,
            key,
            21 * scale,
            WHITE if i == focus else INK,
            True,
        )
        d.text(
            left + 14 * scale,
            y + 75 * scale,
            body,
            13.4 * scale,
            WHITE if i == focus else GRAY,
            False,
            span - 23 * scale,
        )
        if i < 3:
            d.text(
                left + span + 3 * scale,
                y + 55 * scale,
                "→",
                18 * scale,
                MINT if d.dark else TEAL,
                True,
                23 * scale,
            )


def receipt_bars(d, x, y, w, step=55, sz=14):
    # Same 40 receipt documents in each arm.
    names = ["B0   One pass", "B1   Checks", "B2   Uniform", "B3   Adaptive"]
    for i, r in enumerate(C[:4]):
        top = y + i * step
        d.text(x, top, names[i], sz, TEAL if i == 3 else INK, True, 128)
        l = x + 141
        d.box(l, top + 4, w - 210, 12, LINE, 4)
        d.box(l, top + 4, (w - 210) * r["calls"] / 80, 12, TEAL if i == 3 else SLATE, 4)
        d.text(x + w - 57, top - 2, str(r["calls"]), sz + 1, INK, True, 40)


def pitch():
    d = Art(OUT / "pitch", editable=True)
    d.page(NAVY)
    mark(d, 48, 36, True)
    d.text(678, 42, "PATRAM INNOVISION     /     TRACK 3", 11, MINT, True, 245)
    d.text(48, 114, "Would you post\nthis invoice?", 43, WHITE, True, 440, 1.13)
    d.text(
        50, 244, "The digits match. The reader missed the label.", 17, MINT, True, 410
    )
    d.text(
        50,
        308,
        "LekhaGuard gives a wholesaler’s bookkeeper the source page, a reason to check and a record of every correction.",
        17,
        SOFT,
        False,
        365,
    )
    d.box(493, 101, 416, 339, N2, 14)
    d.box(518, 129, 366, 183, WHITE, 10)
    d.text(539, 151, "PURCHASE INVOICE     /     FX-11-301", 12, TEAL, True)
    d.box(540, 184, 320, 1, LINE)
    d.text(540, 202, "Grand total", 16, GRAY, True)
    d.text(539, 227, "INR 9,892.05", 34, NAVY, True)
    d.text(522, 339, "MODEL VALUE", 11, SOFT, True)
    d.text(522, 363, "9,892.05", 24, WHITE, True)
    d.text(696, 339, "LABEL RETURNED", 11, SOFT, True)
    d.text(696, 363, "Missing", 24, GOLD, True)
    d.text(
        49,
        474,
        "REVIEW THE RECORDED INVOICE  →",
        13,
        MINT,
        True,
        361,
        link=SITE + "/demo",
    )
    d.text(
        520,
        474,
        "Fictional input  /  Actual Patram development read",
        12,
        SOFT,
        False,
        391,
    )
    head(
        d,
        "01    /    Review",
        "One page, two reads, one human decision",
        "The bookkeeper sees the original claim before approving a change.",
    )
    d.image("recorded", 36, 163, 464, 313)
    for i, (t, s) in enumerate(
        [
            (
                "Inspect the page",
                "Compare the amount with its printed role. Open the exact margin crop used for the reread.",
            ),
            (
                "Resolve the field",
                "Confirm or correct the value and give a reason. Arithmetic is checked separately.",
            ),
            (
                "Approve a snapshot",
                "Open fields block export. JSON keeps the machine answer, human history and approval.",
            ),
        ]
    ):
        top = 169 + 104 * i
        d.box(525, top + 5, 31, 30, SEA, 6)
        d.text(533, top + 11, f"0{i + 1}", 11, TEAL, True)
        d.text(571, top, t, 17, INK, True)
        d.text(571, top + 29, s, 14, GRAY, False, 339)
    head(
        d,
        "02    /    Method",
        "Spend the second read on uncertain fields",
        "Each page gets one initial read and at most one additional call per policy.",
    )
    flow(d, 44, 184, 872)
    d.box(44, 354, 873, 104, NAVY, 10)
    d.text(66, 374, "What the model sees", 17, MINT, True)
    d.text(
        66,
        407,
        "A crop around detected ink, or the full page.",
        14,
        WHITE,
        False,
        373,
    )
    d.text(481, 374, "What stays separate", 17, MINT, True)
    d.text(
        481,
        407,
        "Scoring labels, human revisions and approvals never feed the reader.",
        14,
        WHITE,
        False,
        412,
    )
    head(
        d,
        "03    /    Experiment",
        "260 of 420 cases reached the scoring step",
        "Each attempted case has five paired policy rows. The 160 held-out cases remain unrun.",
    )
    d.text(44, 174, "FROZEN PLAN   /   CASES", 11, TEAL, True)
    pos = 44
    for i, (key, num, desc, col) in enumerate(
        [
            ("Development", 160, "120 invoices  +  40 receipts", TEAL),
            ("Calibration", 100, "60 invoices  +  40 receipts", BLUE),
            ("Held-out test", 160, "60 invoices  +  100 receipts", LINE),
        ]
    ):
        w = 862 * num / 420
        d.box(pos, 199, w, 137, col, 7)
        d.text(pos + 15, 213, key, 15, INK if i == 2 else WHITE, True)
        d.text(pos + 15, 240, str(num), 34, INK if i == 2 else WHITE, True)
        d.text(pos + 15, 299, desc, 12, INK if i == 2 else WHITE, False, w - 20)
        pos += w + 5
    d.text(44, 363, "120 fictional sources", 18, INK, True)
    d.text(
        44,
        396,
        "One clean and one stressed case per source. Layouts stay in separate splits.",
        14,
        GRAY,
        False,
        276,
    )
    d.text(351, 363, "180 public receipts", 18, INK, True)
    d.text(
        351,
        396,
        "CORD v2, Indonesian receipts. Only annotated amounts are scored.",
        14,
        GRAY,
        False,
        250,
    )
    d.text(642, 363, "776 physical calls", 18, INK, True)
    d.text(
        642,
        396,
        "Five invalid responses retained. Initial reads are shared across policies.",
        14,
        GRAY,
        False,
        273,
    )
    head(
        d,
        "04    /    Invoice results",
        "Accurate digits can still require review",
        "Development  /  120 invoice cases  /  60 independent sources  /  960 field opportunities",
    )
    for i, (label, count, den, caption, col) in enumerate(
        [
            (
                "Supported values matched",
                898,
                900,
                "Single pass · 99.8% of supported fields",
                TEAL,
            ),
            (
                "Unsupported answers accepted",
                55,
                60,
                "Single pass · 55 false acceptances",
                RUST,
            ),
            (
                "Clean invoices sent to review",
                60,
                60,
                "Adaptive · all clean invoices needed review",
                BLUE,
            ),
        ]
    ):
        y = 175 + i * 99
        d.text(45, y, label, 15, INK, True, 366)
        d.text(428, y, f"{count} / {den}", 15, col, True, 107)
        d.box(46, y + 32, 474, 12, LINE, 5)
        d.box(46, y + 32, 474 * count / den, 12, col, 5)
        d.text(46, y + 51, caption, 12.5, GRAY)
    d.box(554, 171, 362, 294, NAVY, 12)
    d.text(577, 196, "ADAPTIVE REREAD   /   B3", 12, MINT, True)
    d.text(575, 223, "1 of 960", 35, WHITE, True)
    d.text(578, 273, "fields accepted automatically", 15, WHITE, True)
    d.text(
        578,
        310,
        "957 needed review. Two were withheld. No unsupported answers passed.",
        15,
        SOFT,
        False,
        308,
    )
    d.text(
        578,
        389,
        "Calibration disabled automatic invoice acceptance because too few fields passed the label checks.",
        14,
        GOLD,
        False,
        313,
    )
    head(
        d,
        "05    /    Receipt results",
        "Selective rereading used 17 fewer calls",
        "Development  /  40 CORD receipts  /  68 annotated amounts  /  shared first reads",
    )
    d.text(46, 173, "MODEL CALLS", 11, TEAL, True)
    receipt_bars(d, 46, 211, 478)
    d.text(547, 173, "CORRECT / ACCEPTED", 11, TEAL, True)
    d.text(758, 173, "READ TIME", 11, TEAL, True)
    for i, r in enumerate(C[:4]):
        y = 209 + 55 * i
        d.text(
            550, y, f"{r['correct']} / {r['accept']}", 17, TEAL if i == 3 else INK, True
        )
        d.text(758, y, f"{r['model_ms'] / 1000:.1f} s", 16, GRAY)
    d.box(44, 418, 872, 56, SEA, 8)
    d.text(
        59,
        434,
        "Checks alone accepted 41 correct answers in 40 calls. Adaptive rereading did not beat that baseline.",
        14,
        TEAL,
        True,
        846,
    )
    head(
        d,
        "06    /    Decision",
        "Keep the bookkeeper in control",
        "A recorded review is available today. Live reading and held-out accuracy remain unverified.",
        True,
    )
    for i, (tag, title, desc) in enumerate(
        [
            (
                "01",
                "Useful extraction",
                "The compact reader returned all eight fields on the first development invoice.",
            ),
            (
                "02",
                "Clear limitation",
                "Missing label evidence prevented useful invoice automation. Zero observed errors would still leave uncertainty.",
            ),
            (
                "03",
                "Next experiment",
                "Validate value-to-label links on new layouts and measure review time with bookkeepers.",
            ),
        ]
    ):
        x = 44 + 294 * i
        d.box(x, 178, 280, 208, N2, 10)
        d.text(x + 18, 195, tag, 13, MINT, True)
        d.text(x + 18, 231, title, 18, WHITE, True, 248)
        d.text(x + 18, 269, desc, 14, SOFT, False, 240)
    for x, t, u in [
        (45, "Open the workspace  →", SITE + "/demo"),
        (340, "Explore the data  →", SITE + "/evaluation"),
        (633, "Reproduce on GitHub  →", GIT),
    ]:
        d.text(x, 423, t, 16, MINT, True, 270, link=u)
    notes = [
        "Ask the audience what they would check before posting this purchase invoice. Both reads agree on 9,892.05. The printed grand total is clear, but the model omitted the role. The amount is real model output on a fictional page.",
        "Open the recorded invoice. Compare the last printed line with the selected field. Show the reread region and revision history. Remove the grouping comma and record the reason. Unresolved fields block export. Human changes stay out of model scoring.",
        "Patram is the only reader. The first pass sees pixels and requested keys. The rules inspect formats, evidence and arithmetic. Uncertain fields share a second call with no first answer in its prompt. A margin crop can cover nearly the entire page. There is no word-level locator.",
        "The frozen plan contains 120 fictional invoices, one stress variant for each, and 180 Indonesian receipts. We ran 160 development and 100 calibration cases. The 160 held-out cases are pending. Five schema failures on two receipts remain counted. Baselines share the initial calls.",
        "The first denominator contains 900 supported fields. The second contains 60 fields for which a guess would be unsupported. A single pass got two supported answers wrong and accepted 55 unsupported answers. The stricter adaptive policy passed just one field out of 960. All clean invoices needed review. That is too little coverage to claim reliable automation.",
        "On the same 40 receipts, selective rereading reduced logical calls from 80 to 63 and accepted four more correct amounts than uniform repetition. Checks alone accepted 41 for only 40 calls. The 39 adaptive acceptances came from 22 sources. With no observed source errors the one-sided 95 percent upper error bound still reaches 12.7 percent.",
        "Invite the audience to try the workspace and reproduce the pilot on CPU. The website serves recorded Patram evidence. The frozen thresholds disable automatic acceptance on invoices. The next milestone is the authorized held-out evaluation. A subsequent study should improve the link between values and labels and measure actual review effort.",
    ]
    for slide, note in zip(d.prs.slides, notes, strict=True):
        slide.notes_slide.notes_text_frame.text = note
    d.end()


def brief():
    d = Art(OUT / "writeup", 595, 842)

    def start(heading, desc):
        d.page(WHITE)
        d.box(0, 0, 595, 161, NAVY)
        mark(d, 35, 20, True)
        d.text(359, 29, "TRACK 3    /    ZERO SILENT ERRORS", 10, MINT, True, 202)
        d.text(34, 61, heading, 25, WHITE, True, 530)
        d.text(36, 104, desc, 12.5, SOFT, False, 519)
        d.box(35, 783, 525, 1, LINE)
        for x, t, url in [
            (35, "Review an invoice", SITE + "/demo"),
            (177, "Explore the results", SITE + "/evaluation"),
            (332, "Code and evidence", GIT),
        ]:
            d.text(x, 797, t + "  →", 10, TEAL, True, 134, link=url)
        d.text(516, 797, f"0{d.num} / 02", 10, GRAY, True, 56)

    def section(y, t):
        d.text(35, y, t, 16, TEAL, True, 526)

    def body(y, t):
        return d.text(35, y, t, 11.4, INK, False, 519, 1.38)

    start(
        "The digits match. What do they mean?",
        "A wholesaler’s bookkeeper needs to know which number belongs in the ledger. A correct amount beside the wrong label can still produce a posting error.",
    )
    d.image("recorded", 35, 179, 306, 219)
    d.text(361, 184, "FX-11-301", 12, TEAL, True)
    d.text(359, 207, "INR 9,892.05", 21, INK, True)
    d.text(
        361,
        252,
        "Both reads agree on the digits. Patram omitted the label linking the amount to the grand total. The policy asks a person to verify it.",
        11.5,
        INK,
        False,
        196,
        1.4,
    )
    d.text(
        361,
        354,
        "Recorded model output on a fictional development invoice.",
        10,
        GRAY,
        False,
        185,
    )
    section(414, "A review the bookkeeper can trace")
    body(
        447,
        "Inspect the source page, the actual reread region and the reason for review. Confirm the printed role or correct the value with a note. Open issues block approval. CSV keeps original and reviewed values. JSON also carries the model record, human history and approval. A later edit invalidates approval.",
    )
    flow(d, 35, 534, 525, 0.64)
    section(648, "Which fields deserve another read?")
    body(
        680,
        "Patram 1.5 reads rendered pixels. The policy checks formatting, label evidence, conflicting values and arithmetic. The adaptive arm groups uncertain fields into at most one extra call per page. Margin trimming offers context without claiming word-level coordinates. Calibration uses a separate split and can disable automatic acceptance.",
    )
    start(
        "A measured trade-off in 260 cases",
        "Kaggle  /  One T4  /  Patram 1.5 7B in NF4 with FP16 computation. The frozen test remains unrun. These findings cover development and calibration only.",
    )
    section(178, "Study design")
    body(
        209,
        "The plan pairs 120 fictional invoices with 120 stress variants, then adds 180 Indonesian CORD v2 receipts. Layouts and sources stay in separate splits. We scored 160 development and 100 calibration cases. The remaining 160 are held out. Shared first reads keep comparisons paired. Five invalid calls across two cases remain in the 776 physical calls.",
    )
    section(295, "Development results by policy")
    d.text(
        36,
        325,
        "Invoices (120 cases, 960 fields)    •    CORD receipts (40 cases, 68 annotated amounts)",
        10.4,
        GRAY,
        True,
        528,
    )
    for j, items in enumerate(
        [["Policy", "Correct / accepted", "Calls", "Correct / accepted", "Calls"]]
        + [
            [
                name,
                f"{I[i]['correct']} / {I[i]['accept']}",
                str(I[i]["calls"]),
                f"{C[i]['correct']} / {C[i]['accept']}",
                str(C[i]["calls"]),
            ]
            for i, name in enumerate(
                [
                    "B0   Single pass",
                    "B1   Checks",
                    "B2   Uniform reread",
                    "B3   Adaptive reread",
                ]
            )
        ]
    ):
        y = 348 + 26 * j
        d.box(
            35,
            y,
            525,
            26,
            NAVY if j == 0 else SEA if j == 4 else PAPER if j % 2 else WHITE,
        )
        for x, t in zip([43, 182, 300, 368, 503], items):
            d.text(
                x,
                y + 6,
                t,
                10,
                WHITE if j == 0 else TEAL if j == 4 else INK,
                j in (0, 4) or x == 43,
            )
    d.text(
        36,
        485,
        "B4 uses B3 decisions before calibration. Zero accepted fields means precision is undefined.",
        10,
        GRAY,
        False,
        525,
    )
    section(510, "What changed with stricter checks?")
    body(
        540,
        "Invoices. One pass matched 898 of 900 supported fields but accepted 55 of 60 unsupported answers. Adaptive rereading accepted one correct field, sent 957 to review and withheld two. Every clean invoice needed review. Missing labels dominated. Calibration disabled automatic invoice acceptance.",
    )
    body(
        614,
        "Receipts. Adaptive rereading used 17 fewer calls than uniform rereading and accepted 39 correct amounts versus 35. Checks alone accepted 41 at lower cost. Even with no observed errors across 22 accepting sources, the one-sided 95% upper bound on source error is about 12.7%.",
    )
    d.box(35, 694, 525, 75, SEA, 7)
    d.text(47, 704, "Next decision", 11, TEAL, True)
    d.text(
        47,
        722,
        "Keep human approval. Run the frozen test before changing the policy. Assess label grounding and time spent reviewing in a new study. The demo replays saved reads. Live uploads, Hindi extraction and customer time savings remain unverified.",
        10,
        INK,
        False,
        497,
    )
    d.end()


if __name__ == "__main__":
    pitch()
    brief()
