"""Crisp text via Pillow, cached as BGRA sprites and alpha-blended onto frames."""
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import config as C


WEIGHTS = {"light": b"Light", "thin": b"Thin", "sans": b"Regular"}


@lru_cache(maxsize=32)
def _font(kind: str, size: int):
    for path in (C.MONO_FONTS if kind == "mono" else C.SANS_FONTS):
        try:
            font = ImageFont.truetype(path, size)
        except OSError:
            continue
        if kind in WEIGHTS:
            try:
                font.set_variation_by_name(WEIGHTS[kind])
            except (OSError, ValueError):
                pass  # not a variable font: keep its default weight
        return font
    return ImageFont.load_default(size)


@lru_cache(maxsize=1024)
def _sprite(s: str, size: int, color: tuple, kind: str) -> np.ndarray:
    font = _font(kind, size)
    stroke = 1 if kind in ("light", "thin") else 2
    l, t, r, b = font.getbbox(s, stroke_width=stroke)
    img = Image.new("RGBA", (r - l + 4, b - t + 4), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((2 - l, 2 - t), s, font=font, fill=(color[2], color[1], color[0], 255),
                             stroke_width=stroke, stroke_fill=(0, 0, 0, 110))
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGBA2BGRA)


def blit(dst: np.ndarray, src: np.ndarray, x: int, y: int) -> None:
    """Alpha-blend a BGRA sprite with its top-left at (x, y), clipped to the frame."""
    h, w = src.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, dst.shape[1]), min(y + h, dst.shape[0])
    if x0 >= x1 or y0 >= y1:
        return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x]
    a = s[..., 3:4].astype(np.float32) / 255.0
    roi = dst[y0:y1, x0:x1]
    roi[:] = (s[..., :3] * a + roi * (1 - a)).astype(np.uint8)


def put(dst, s, x, y, size=14, color=C.WHITE, kind="mono", align="left") -> int:
    """Draw text with its top at y. Returns the text width."""
    spr = _sprite(s, int(size), color, kind)
    w = spr.shape[1]
    x = {"left": x, "center": x - w // 2, "right": x - w}[align]
    blit(dst, spr, int(x), int(y))
    return w


def lines(dst, rows, x, y, size=13, gap=4, color=C.WHITE, align="left") -> None:
    for i, row in enumerate(rows):
        put(dst, row, x, y + i * (size + gap), size, color, align=align)
