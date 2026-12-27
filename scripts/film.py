"""Render the 1080p walkthrough with real recorded sources, captions and a supplied voice track.

Run after scripts/submission.py. Pass --audio-dir with subfolders 0 through 8, each
containing one 48 kHz stereo 16-bit WAV matching the durations in narration.json.
Use --capture .local/edits after running scripts/record_review.py to include the UI steps.
--frames-only renders the storyboard, timed transcript and caption file without audio.
"""

import argparse
import json
import subprocess
import textwrap
import wave
from pathlib import Path

import pypdfium2 as pdf
from imageio_ffmpeg import get_ffmpeg_exe
from PIL import Image
from reportlab.lib.utils import ImageReader

from submission import (
    BLUE,
    GOLD,
    GRAY,
    INK,
    LINE,
    MINT,
    N2,
    NAVY,
    OUT,
    REPORT,
    ROOT,
    RUST,
    SOFT,
    TEAL,
    WHITE,
    Art,
    flow,
    mark,
    pdfmetrics,
)

TMP = ROOT / ".local/film"
TMP.mkdir(exist_ok=True, parents=True)
TAKES = json.loads(Path(__file__).with_name("narration.json").read_bytes())
TOPICS = [
    "The posting risk",
    "Meet LekhaGuard",
    "Check the source",
    "Review and approve",
    "How Patram reads",
    "The experiment",
    "The cost of caution",
    "Receipt comparison",
    "What comes next",
]
SHOTS = [
    "Illustrative posting example and ledger risk.",
    "Recorded purchase invoice and model total.",
    "Review panel, actual margin crop and read history.",
    "Demonstration edit, pending fields and approval.",
    "Read, check, reread and decide. Calibration is separate.",
    "Frozen split diagram and supported field count.",
    "Unsupported answers, review burden and calibration gate.",
    "Logical calls alongside correct accepted amounts.",
    "Held-out status, printed labels and review link.",
]


def clock(t):
    v = round(t * 1000)
    return f"00:{v // 60000:02d}:{v // 1000 % 60:02d},{v % 1000:03d}"


def trimmed(take, point):
    return round(
        point - sum(max(0, min(point, end) - begin) for begin, end in take["trim"]), 3
    )


def script():
    time = 0
    rows = []
    captions = []
    lines = [
        "# LekhaGuard walkthrough",
        "",
        "English synthetic narration. Recorded Patram development output. Review actions are demonstrated on fictional data. The ledger example is illustrative.",
        "",
    ]
    for i, take in enumerate(TAKES):
        lines.extend([f"## {clock(time)[3:8]}  {TOPICS[i]}", "", SHOTS[i], ""])
        words = []
        for j, cue in enumerate(take["transcript"]):
            txt = cue["text"]
            words.append(txt)
            rows.append(
                (time + (trimmed(take, cue["start"]) - 0.1 if j else 0), i, j, txt)
            )
            captions.append(
                str(len(rows))
                + "\n"
                + clock(time + trimmed(take, cue["start"]))
                + " --> "
                + clock(time + trimmed(take, cue["end"]))
                + "\n"
                + textwrap.fill(txt, width=44)
                + "\n"
            )
        lines.extend([" ".join(words), ""])
        time += trimmed(take, take["seconds"])
    (OUT / "demo_script.md").write_text("\n".join(lines), encoding="utf8", newline="\n")
    (OUT / "LekhaGuard.en.srt").write_text(
        "\n".join(captions), encoding="utf8", newline="\n"
    )
    return rows, time


def center(d, x, y, title, size, c=WHITE, b=True):
    w = pdfmetrics.stringWidth(title, "Bold" if b else "Body", size)
    d.text(x - w / 2, y, title, size, c, b, w + 14)


def crop(d, path, x, y, w, h, src=None):
    if isinstance(path, str):
        path = OUT / f"screenshots/{path}.png"
    a, b = ImageReader(str(path)).getSize()
    u, v, sw, sh = src or (0, 0, a, b)
    assert 0 <= u < u + sw <= a and 0 <= v < v + sh <= b, (path, src, a, b)
    scale = min(w / sw, h / sh)
    x += (w - sw * scale) / 2
    y += (h - sh * scale) / 2
    pdf = d.pdf
    pdf.saveState()
    mask = pdf.beginPath()
    mask.rect(x, d.h - y - sh * scale, sw * scale, sh * scale)
    pdf.clipPath(mask, stroke=0)
    pdf.drawImage(
        str(path), x - u * scale, d.h - y - (b - v) * scale, a * scale, b * scale
    )
    pdf.restoreState()


def headline(d, label, number, detail, accent=MINT):
    center(d, 480, 108, label, 22, SOFT)
    center(d, 480, 161, number, 83, accent)
    center(d, 480, 318, detail, 22, WHITE, False)


def demo(d, t, s, n, area=None, tag="RECORDED READ"):
    d.text(43, 115, tag, 13, MINT, True, 305)
    d.text(42, 157, t, 32, WHITE, True, 310, 1.14)
    d.text(43, 291, s, 17, SOFT, False, 296, 1.33)
    d.box(356, 79, 565, 352, N2, 12)
    crop(d, n, 365, 87, 547, 336, area)


def scene(d, i, j):
    page = ROOT / "apps/web/public" / REPORT["recordings"][0]["images"][0].lstrip("/")
    if i == 0:
        if j < 2:
            d.text(48, 122, "Purchase invoice", 18, MINT, True)
            d.text(
                46,
                173,
                "The digits match." if not j else "What do they mean?",
                34,
                WHITE,
                True,
                395,
            )
            d.text(
                48,
                279,
                "Can this amount go straight into the ledger?"
                if not j
                else "A bookkeeper needs the printed role as well as the number.",
                19,
                SOFT,
                False,
                340,
            )
            d.box(463, 107, 444, 270, WHITE, 14)
            d.text(495, 141, "NILORA SUPPLIES    /    FX-11-301", 15, TEAL, True)
            d.box(495, 191, 379, 1, LINE)
            d.text(
                495,
                212,
                "Patram value" if not j else "Printed role returned by model",
                17,
                GRAY,
                True,
            )
            d.text(
                493,
                255,
                "9,892.05" if not j else "Missing",
                45,
                INK if not j else RUST,
                True,
            )
        else:
            center(d, 480, 93, "Which amount belongs in the ledger?", 32)
            for k, (role, amt) in enumerate(
                [("Amount paid", "INR 2,000"), ("Amount due", "INR 7,000")]
            ):
                x = 96 + 396 * k
                d.box(x, 177, 371, 147, WHITE, 11)
                d.text(x + 23, 198, role, 18, GRAY, True)
                d.text(x + 21, 237, amt, 37, TEAL if k else RUST, True)
            center(
                d,
                480,
                363,
                "Illustrative example"
                if j == 2
                else "Swapping the labels changes the entry by INR 5,000.",
                20,
                GOLD,
            )
    elif i == 1:
        if j == 0:
            demo(
                d,
                "Meet\nLekhaGuard",
                "Review a purchase invoice with its original page in view.",
                "recorded",
                tag="BOOKKEEPER WORKSPACE",
            )
        if j == 1:
            demo(
                d,
                "Patram 1.5",
                "The model read the page pixels on a Kaggle T4. This example replays that result.",
                page,
                (0, 0, 1000, 990),
            )
        if j == 2:
            demo(
                d,
                "Grand total",
                "Both model reads returned 9,892.05. Compare that with the last line.",
                page,
                (465, 695, 445, 274),
            )
        if j == 3:
            demo(
                d,
                "Label missing",
                "The format passed. The model did not supply a clear role for the number.",
                "recorded",
                PANEL,
            )
    elif i == 2:
        data = [
            (
                "Review the source",
                "A reason appears with the selected amount.",
                "recorded",
                PANEL,
            ),
            (
                "Reread area",
                "The second call used a crop inside the page margins.",
                "recorded-region",
                LEFT,
            ),
            (
                "Keep the context",
                "The reader sees the line items, tax and totals together.",
                page,
                (22, 51, 957, 1176),
            ),
            (
                "Read boundaries",
                "These coordinates describe the input to the second read.",
                "recorded-reads",
                DIAG,
            ),
        ]
        demo(d, *data[j])
    elif i == 3:
        data = [
            (
                "Record a reason",
                "We remove the grouping comma after checking the printed total.",
                "recorded-edit",
                EDIT,
            ),
            (
                "Keep both values",
                "Patram returned 9,892.05. Our reviewed value is 9892.05.",
                "recorded-edit",
                (492, 347, 455, 155),
            ),
            (
                "Resolve open fields",
                "Any unresolved field blocks approval. This was the initial state.",
                "pending",
                EXPORT,
            ),
            (
                "Approve and export",
                "CSV carries both values. JSON includes the original reads and edit history.",
                "recorded-export",
                EXPORT,
            ),
        ]
        demo(d, *data[j], tag="DEMONSTRATION EDIT")
    elif i == 4:
        center(
            d,
            480,
            89,
            [
                "From pixels to a review decision",
                "Check each proposed value",
                "One extra call per uncertain page",
                "Set thresholds on separate cases",
            ][j],
            30,
        )
        flow(d, 44, 166, 872, focus=j)
        center(
            d,
            480,
            363,
            [
                "Only Patram reads the document.",
                "The role of a number matters just as much as its format.",
                "Group the uncertain fields into one request.",
                "A policy can disable automatic acceptance.",
            ][j],
            20,
            MINT,
        )
    elif i == 5:
        if j < 2:
            center(d, 480, 94, "260 cases scored   /   420 planned", 31)
            x = 48
            for k, (name, num, info, col) in enumerate(
                [
                    ("Development", 160, "120 invoices + 40 receipts", TEAL),
                    ("Calibration", 100, "60 invoices + 40 receipts", BLUE),
                    ("Test pending", 160, "Held out", N2),
                ]
            ):
                w = 850 * num / 420
                d.box(x, 182, w, 164, col, 9)
                d.text(x + 16, 199, name, 18, WHITE, True)
                d.text(x + 15, 233, str(num), 42, MINT if k < 2 else GOLD, True)
                d.text(x + 16, 307, info, 13, WHITE, False, w - 23)
                x += w + 6
            center(
                d,
                480,
                374,
                "776 physical model calls"
                if not j
                else "Fictional invoices and Indonesian CORD v2 receipts",
                18,
                SOFT,
            )
        else:
            headline(
                d,
                "Single pass   /   Invoice development",
                "120 cases" if j == 2 else "898 / 900",
                "60 original invoices, each with a stress variant"
                if j == 2
                else "Supported values matched on the first pass",
            )
    elif i == 6:
        headline(
            d,
            *[
                (
                    "Single pass   /   Unsupported fields",
                    "55 / 60",
                    "Unsupported answers passed through",
                    GOLD,
                ),
                (
                    "Adaptive reread   /   Unsupported fields",
                    "0 / 60",
                    "No unsupported answers passed in development",
                    MINT,
                ),
                (
                    "Adaptive reread   /   Clean invoices",
                    "60 / 60",
                    "Every clean invoice went to review",
                    GOLD,
                ),
                (
                    "Adaptive reread   /   Invoice development",
                    "1 / 960",
                    "Just one field accepted. Calibration then disabled acceptance.",
                    GOLD,
                ),
            ][j],
        )
    elif i == 7:
        center(d, 480, 84, "40 development receipts", 29)
        d.text(88, 162, "POLICY", 13, MINT, True)
        d.text(308, 162, "MODEL CALLS", 13, MINT, True)
        d.text(712, 162, "CORRECT / ACCEPTED", 13, MINT, True)
        for k, (name, calls, acc) in enumerate(
            [("Uniform", 80, 35), ("Adaptive", 63, 39), ("Checks only", 40, 41)]
        ):
            if k == 2 and j < 2:
                continue
            y = 207 + 60 * k
            d.text(87, y, name, 19, WHITE, True)
            d.box(
                308,
                y + 6,
                295 * calls / 80,
                16,
                MINT if k == 1 else GOLD if k == 2 else SOFT,
                5,
            )
            d.text(620, y, str(calls), 19, WHITE, True)
            if j:
                d.text(723, y, f"{acc} / {acc}", 19, WHITE, True)
        center(
            d,
            480,
            392,
            [
                "17 fewer calls with adaptive rereading",
                "Four more correct answers accepted",
                "Checks alone did best on both measures",
                "68 annotated amounts across all 40 receipts",
            ][j],
            19,
            MINT,
        )
    elif i == 8:
        if j == 0:
            headline(
                d,
                "Frozen held-out test",
                "160 cases",
                "Pending   /   No test accuracy claim",
                GOLD,
            )
        if j == 1:
            demo(
                d,
                "Connect value to label",
                "Verify each printed role on unseen layouts before allowing automatic posting.",
                page,
                (465, 695, 445, 274),
                tag="NEXT EXPERIMENT",
            )
        if j == 2:
            demo(
                d,
                "Review the evidence",
                "See what the model read and why it asked for help.",
                "recorded",
            )
        if j == 3:
            center(d, 480, 107, "LekhaGuard", 51, MINT)
            center(d, 480, 208, "Inspect the page. Keep the original.", 27)
            d.box(171, 291, 618, 73, N2, 11)
            center(d, 480, 310, "lekhaguard-patram.vercel.app/demo", 24, MINT)
            center(
                d,
                480,
                390,
                "Recorded Patram 1.5 reads   /   English and Hindi interface",
                15,
                SOFT,
            )


PANEL = (750, 554, 630, 337)
LEFT = (69, 205, 674, 725)
DIAG = (480, 324, 480, 352)
EDIT = (480, 283, 480, 438)
EXPORT = (479, 341, 482, 320)
FPS = 25


def frames(rows):
    d = Art(TMP / "story")
    for idx, (_, i, j, txt) in enumerate(rows):
        d.page(NAVY)
        mark(d, 40, 23, True)
        d.text(611, 27, f"0{i + 1}   /   {TOPICS[i].upper()}", 14, MINT, True, 338)
        d.box(40, 62, 880, 1, N2)
        scene(d, i, j)
        d.box(0, 451, 960, 89, "061A29")
        d.box(0, 450, 960 * (idx + 1) / len(rows), 2, MINT)
        parts = textwrap.wrap(txt, width=63)
        assert len(parts) <= 2
        for k, p in enumerate(parts):
            center(
                d, 480, (480 if len(parts) == 1 else 466) + 26 * k, p, 19, WHITE, False
            )
    d.end()
    sheet = Image.new("RGB", (1280, 9 * 182), "#557486")
    with pdf.PdfDocument(TMP / "story.pdf") as doc:
        for idx, pdfpage in enumerate(doc):
            img = pdfpage.render(scale=2).to_pil().convert("RGB")
            img.save(TMP / f"still{idx}.png", compress_level=1)
            img.thumbnail((318, 179))
            sheet.paste(img, ((idx % 4) * 320, (idx // 4) * 182))
    sheet.save(TMP / "storyboard.jpg", quality=95)
    # Thumbnail uses the same typography with an enlarged detail from the actual invoice.
    d = Art(TMP / "cover")
    d.page(NAVY)
    mark(d, 48, 43, True)
    d.text(49, 127, "Would you\npost this\ninvoice?", 65, WHITE, True, 454, 1.10)
    d.text(50, 418, "Patram 1.5   /   Invoice review", 21, MINT, True, 448)
    d.box(519, 77, 392, 388, N2, 17)
    d.box(539, 99, 352, 239, WHITE, 13)
    crop(
        d,
        ROOT / "apps/web/public" / REPORT["recordings"][0]["images"][0].lstrip("/"),
        549,
        109,
        332,
        219,
        (475, 700, 424, 254),
    )
    center(d, 715, 365, "Label missing", 29, GOLD)
    center(d, 715, 411, "in the model response", 16, SOFT)
    d.end()
    with pdf.PdfDocument(TMP / "cover.pdf") as doc:
        doc[0].render(scale=4 / 3).to_pil().convert("RGB").save(
            OUT / "thumbnail.jpg", quality=96
        )


def motion(base, idx, n, area, edits):
    # Keep the observed browser state visible for a readable interval.
    x, y, w, h = area
    f = min(1094 / w, 672 / h)
    ww, hh = round(w * f), round(h * f)
    used = 0
    with Image.open(TMP / f"still{idx}.png") as still:
        for name, until in edits:
            with Image.open(base / (name + ".png")) as screen:
                assert screen.size == (1440, 1000)
                im = (
                    screen.convert("RGB")
                    .crop((x, y, x + w, y + h))
                    .resize((ww, hh), Image.Resampling.LANCZOS)
                )
            frame = still.copy()
            frame.paste(im, (round(1277 - ww / 2), round(510 - hh / 2)))
            key = f"step_{idx}_{name}"
            frame.save(TMP / (key + ".png"), compress_level=1)
            end = round(n * until)
            yield key, end - used
            used = end
    assert used == n


def render(rows, duration, audio_dir, capture):
    with wave.open(str(TMP / "narration.wav"), "wb") as out:
        out.setparams((2, 2, 48000, 0, "NONE", ""))
        for i, take in enumerate(TAKES):
            (source,) = (audio_dir / str(i)).glob("*.wav")
            with wave.open(str(source)) as clip:
                assert clip.getparams()[:3] == (2, 2, 48000)
                assert clip.getnframes() == round(take["seconds"] * 48000)
                samples = clip.readframes(clip.getnframes())
                # Remove a short click in each take's silent lead-in without changing timing.
                silence = round(0.14 * 48000) * 4
                samples = bytes(silence) + samples[silence:]
                pos = 0
                for first, last in take["trim"]:
                    out.writeframes(samples[pos : round(first * 48000) * 4])
                    pos = round(last * 48000) * 4
                out.writeframes(samples[pos:])
    files = []

    def hold(file, n):
        files.extend([f"file '{file}.png'", f"duration {n / FPS:.4f}"])

    # Cross-dissolve at chapter boundaries. Keep cuts within each demonstration crisp.
    for idx, (start, i, j, txt) in enumerate(rows):
        next_start = rows[idx + 1][0] if idx + 1 < len(rows) else duration
        n = round(next_start * FPS) - round(start * FPS)
        if idx and not j:
            with (
                Image.open(TMP / f"still{idx - 1}.png") as old,
                Image.open(TMP / f"still{idx}.png") as new,
            ):
                for k in range(1, 7):
                    stem = f"mix{idx}_{k}"
                    Image.blend(old, new, k / 7).save(
                        TMP / (stem + ".png"), compress_level=1
                    )
                    hold(stem, 1)
                    n -= 1
        shots = {
            9: (LEFT, [("before", 0.31), ("after", 1)]),
            12: (
                EDIT,
                [
                    ("amount", 0.22),
                    ("changed", 0.38),
                    ("note0", 0.46),
                    ("note1", 0.54),
                    ("note2", 0.62),
                    ("note3", 0.79),
                    ("save", 1),
                ],
            ),
            15: (
                EXPORT,
                [("csv", 0.32), ("switch", 0.42), ("json", 0.73), ("approve", 1)],
            ),
        }
        if capture and idx in shots:
            for key, frames in motion(capture, idx, n, *shots[idx]):
                hold(key, frames)
            n = 0
        if n:
            hold(f"still{idx}", n)
    files.append(f"file 'still{len(rows) - 1}.png'")
    (TMP / "frames.txt").write_text("\n".join(files) + "\n", encoding="ascii")
    ff = get_ffmpeg_exe()
    dest = OUT / "review-preview.mp4"
    subprocess.run(
        [
            ff,
            "-y",
            "-loglevel",
            "warning",
            "-threads",
            "2",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(TMP / "frames.txt"),
            "-i",
            str(TMP / "narration.wav"),
            "-vf",
            f"fps={FPS},fade=t=in:d=0.24,fade=t=out:st={duration - 0.42}:d=0.42,format=yuv420p",
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=8",
            "-ar",
            "48000",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-crf",
            "17",
            "-preset",
            "veryfast",
            "-movflags",
            "+faststart",
            "-metadata",
            "title=LekhaGuard | Would you post this invoice?",
            "-t",
            str(duration),
            str(dest),
        ],
        check=True,
    )
    print(dest, dest.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames-only", action="store_true")
    parser.add_argument("--audio-dir", type=Path, default=ROOT / ".local/narration")
    parser.add_argument("--capture", type=Path)
    args = parser.parse_args()
    rows, duration = script()
    frames(rows)
    if not args.frames_only:
        render(rows, duration, args.audio_dir, args.capture)
