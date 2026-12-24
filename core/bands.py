"""Cuts and enlarges page parts for the zoom reads (BRD 6.2 "How to enlarge").

Trim the empty margins with OpenCV, cut the page into three overlapping bands
(0-45%, 30-75%, 55-100% of the height), and resize each band to 1,600 px width.
"""

from __future__ import annotations

import cv2
import numpy as np

from core import config

WHITE_LEVEL = 200  # pixels darker than this count as ink
MARGIN_PX = 8
MAX_BAND_HEIGHT = 8000  # a thin strip of ink must not grow into a huge image


def _decode(png: bytes) -> np.ndarray:
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("not an image")
    return img


def _encode(img: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        raise ValueError("could not encode image")
    return buf.tobytes()


def trim_margins(img: np.ndarray) -> np.ndarray:
    """Cut away empty borders, keeping a small margin. A blank page is returned as is."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    ink = np.argwhere(gray < WHITE_LEVEL)
    if ink.size == 0:
        return img
    (top, left), (bottom, right) = ink.min(axis=0), ink.max(axis=0)
    h, w = gray.shape
    return img[max(0, top - MARGIN_PX):min(h, bottom + MARGIN_PX + 1),
               max(0, left - MARGIN_PX):min(w, right + MARGIN_PX + 1)]


def _resize_width(img: np.ndarray, width: int) -> np.ndarray:
    """Resize to `width` px wide; a very narrow strip stops at MAX_BAND_HEIGHT px high."""
    h, w = img.shape[:2]
    scale = min(width / w, MAX_BAND_HEIGHT / h)
    if abs(scale - 1) < 1e-9:
        return img
    interp = cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    return cv2.resize(img, size, interpolation=interp)


def page_for_reading(png: bytes, settings: config.Settings | None = None) -> bytes:
    """The whole page with its longest side at `image.longest_side` px (BRD 6.4)."""
    longest = (settings or config.load_settings()).image.longest_side
    img = _decode(png)
    h, w = img.shape[:2]
    scale = longest / max(h, w)
    if abs(scale - 1) > 0.01:
        interp = cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA
        img = cv2.resize(img, (max(1, round(w * scale)), max(1, round(h * scale))),
                         interpolation=interp)
    return _encode(img)


def bands(png: bytes, settings: config.Settings | None = None) -> tuple[bytes, ...]:
    """Three overlapping bands of the trimmed page, each `image.band_width` px wide."""
    settings = settings or config.load_settings()
    img = trim_margins(_decode(png))
    height = img.shape[0]
    out = []
    for low, high in settings.bands:
        part = img[int(height * low):max(int(height * low) + 1, int(height * high))]
        out.append(_encode(_resize_width(part, settings.image.band_width)))
    return tuple(out)
