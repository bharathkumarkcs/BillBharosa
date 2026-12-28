"""File checks, PDF to images, and photo quality (rules S05 and Q01).

Every file is checked by its content, never by its name. Only JPG, PNG and PDF are
allowed. Nothing inside a PDF is ever run: pages are only rendered to pictures.
"""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass

import cv2
import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageOps, UnidentifiedImageError

from core import config

JPEG_MAGIC = b"\xff\xd8\xff"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
PDF_MAGIC = b"%PDF-"
PDF_RENDER_SCALE = 200 / 72  # about 200 dpi
BLUR_LIMIT = 60.0  # variance of the Laplacian below this is "too blurred"
DARK_LIMIT = 70.0  # mean brightness (0-255) below this is "too dark"
PHOTO_MESSAGE = "Photo is not clear, a new photo may help"

Image.MAX_IMAGE_PIXELS = None  # we enforce our own pixel limit before decoding fully


class FileNotAllowed(ValueError):
    """Wrong type, too large, too many pages or a damaged file (error FILE_NOT_ALLOWED)."""


@dataclass(frozen=True)
class PageImage:
    png: bytes
    width: int
    height: int


@dataclass(frozen=True)
class IntakeResult:
    kind: str  # "jpg", "png" or "pdf"
    sha256: str
    pages: tuple[PageImage, ...]
    photo_quality: str | None  # Q01 message, or None when the photo is fine

    @property
    def first_page(self) -> PageImage:
        return self.pages[0]


def sniff(data: bytes) -> str | None:
    if data.startswith(JPEG_MAGIC):
        return "jpg"
    if data.startswith(PNG_MAGIC):
        return "png"
    if data.startswith(PDF_MAGIC):
        return "pdf"
    return None


def _to_rgb(img: Image.Image) -> Image.Image:
    """RGB as a person sees it: transparency over white, 16-bit scaled down, not clipped."""
    if img.mode in ("I;16", "I;16B", "I;16L", "I"):
        wide = np.asarray(img, dtype=np.float64)
        peak = 65535.0 if wide.max() > 255 else 255.0
        img = Image.fromarray(np.clip(wide * 255.0 / peak, 0, 255).astype(np.uint8), "L")
    if img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        white = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        return Image.alpha_composite(white, rgba).convert("RGB")
    return img.convert("RGB")


def _to_png(img: Image.Image) -> PageImage:
    rgb = _to_rgb(img)
    buf = io.BytesIO()
    rgb.save(buf, format="PNG")
    return PageImage(buf.getvalue(), rgb.width, rgb.height)


def _check_pixels(width: int, height: int, limits: config.Limits) -> None:
    if width * height > limits.megapixels * 1_000_000:
        raise FileNotAllowed(f"image has more than {limits.megapixels} million pixels")


def _image_pages(data: bytes, limits: config.Limits) -> tuple[PageImage, ...]:
    try:
        with Image.open(io.BytesIO(data)) as img:
            _check_pixels(img.width, img.height, limits)
            img.load()
            upright = ImageOps.exif_transpose(img)  # phone photos carry their turn in EXIF
            return (_to_png(upright),)
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise FileNotAllowed("the image file is damaged") from exc


def _pdf_pages(data: bytes, limits: config.Limits) -> tuple[PageImage, ...]:
    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as exc:
        raise FileNotAllowed("the PDF file is damaged") from exc
    try:
        if len(pdf) == 0:
            raise FileNotAllowed("the PDF has no pages")
        if len(pdf) > limits.pdf_pages:
            raise FileNotAllowed(f"the PDF has more than {limits.pdf_pages} pages")
        return tuple(_pdf_page(page, limits) for page in pdf)
    except pdfium.PdfiumError as exc:
        raise FileNotAllowed("the PDF file is damaged") from exc
    finally:
        pdf.close()


def _pdf_page(page: pdfium.PdfPage, limits: config.Limits) -> PageImage:
    width, height = page.get_size()
    _check_pixels(int(width * PDF_RENDER_SCALE), int(height * PDF_RENDER_SCALE), limits)
    return _to_png(page.render(scale=PDF_RENDER_SCALE).to_pil())


def sharpness(png: bytes) -> float | None:
    """Variance of the Laplacian of the page in grey: low on a blurred page (D-099)."""
    gray = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
    return None if gray is None else round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 2)


def photo_quality(png: bytes, min_side_px: int) -> str | None:
    """Q01: too blurred, too dark, or shorter than `min_side_px` on one side."""
    gray = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
    if gray is None:
        return PHOTO_MESSAGE
    height, width = gray.shape
    too_small = min(height, width) < min_side_px
    too_dark = float(gray.mean()) < DARK_LIMIT
    too_blurred = float(cv2.Laplacian(gray, cv2.CV_64F).var()) < BLUR_LIMIT
    return PHOTO_MESSAGE if (too_small or too_dark or too_blurred) else None


def render_pages(data: bytes, settings: config.Settings | None = None
                 ) -> tuple[str, tuple[PageImage, ...]]:
    """S05 checks, then pages as PNG, without the photo check (for showing a page)."""
    limits = (settings or config.load_settings()).limits
    if len(data) > limits.file_mb * 1024 * 1024:
        raise FileNotAllowed(f"the file is larger than {limits.file_mb} MB")
    kind = sniff(data)
    if kind is None:
        raise FileNotAllowed("only JPG, PNG and PDF files are allowed")
    return kind, _pdf_pages(data, limits) if kind == "pdf" else _image_pages(data, limits)


def check_file(data: bytes, settings: config.Settings | None = None) -> IntakeResult:
    """S05 checks, then pages as PNG. Raises FileNotAllowed with a plain reason."""
    limits = (settings or config.load_settings()).limits
    kind, pages = render_pages(data, settings)
    return IntakeResult(
        kind=kind,
        sha256=hashlib.sha256(data).hexdigest(),
        pages=pages,
        photo_quality=photo_quality(pages[0].png, limits.min_side_px),
    )
