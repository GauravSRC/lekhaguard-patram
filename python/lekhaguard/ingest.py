"""Render only. Never read a PDF text layer."""

import hashlib
import io
import math
from dataclasses import dataclass

import pypdfium2 as pdf
from PIL import Image, ImageOps

MAX_BYTES = 10_000_000
MAX_PAGES = 5
SIDE = 1800


@dataclass
class Document:
    digest: str
    pages: list[Image.Image]
    transforms: list[dict]


def render(data: bytes, mime: str | None = None) -> Document:
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("file_size")
    expected = next(
        (
            m
            for sig, m in [
                (b"%PDF-", "application/pdf"),
                (b"\xff\xd8\xff", "image/jpeg"),
                (b"\x89PNG\r\n\x1a\n", "image/png"),
            ]
            if data.startswith(sig)
        ),
        None,
    )
    if not expected or (mime and mime != expected):
        raise ValueError("unsupported_signature")
    doc = Document(hashlib.sha256(data).hexdigest(), [], [])

    def add(im, orientation, original):
        if min(im.size) < 48:
            raise ValueError("dimensions")
        if "A" in im.getbands() or "transparency" in im.info:
            rgba = im.convert("RGBA")
            im = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba)
        im = im.convert("RGB")
        im.thumbnail((SIDE, SIDE), Image.Resampling.LANCZOS)
        im.info.clear()
        doc.pages.append(im)
        doc.transforms.append(
            dict(
                original=list(original),
                orientation=orientation,
                rendered=list(im.size),
                mime=expected,
            )
        )

    if expected == "application/pdf":
        try:
            with pdf.PdfDocument(data) as f:
                if pdf.raw.FPDF_GetSecurityHandlerRevision(f) != -1:
                    raise ValueError("encrypted_pdf")
                if not 1 <= len(f) <= MAX_PAGES:
                    raise ValueError("page_count")
                for page in f:
                    w, h = page.get_size()
                    if not (
                        1 <= min(w, h) and max(w, h) <= 20000 and math.isfinite(w + h)
                    ):
                        raise ValueError("dimensions")
                    bitmap = page.render(scale=min(2, SIDE / max(w, h)))
                    add(bitmap.to_pil(), page.get_rotation(), (w, h))
                    bitmap.close()
                    page.close()
        except pdf.PdfiumError as e:
            raise ValueError(
                "encrypted_pdf" if "password" in str(e).lower() else "invalid_pdf"
            ) from None
    else:
        try:
            with Image.open(io.BytesIO(data), formats=["PNG", "JPEG"]) as im:
                if (
                    im.width * im.height > 24_000_000
                    or max(im.size) > 14000
                    or im.n_frames != 1
                ):
                    raise ValueError("dimensions")
                add(ImageOps.exif_transpose(im), im.getexif().get(274, 1), im.size)
        except (OSError, Image.DecompressionBombError):
            raise ValueError("invalid_image") from None
    return doc
