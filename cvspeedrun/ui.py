"""Minimal overlay layout shared by every demo: title, parameter list, right-hand readouts."""
from . import config as C
from .text import put

MARGIN = 28
TITLE_Y = 34
PARAM_SIZE = 15


def title(img, text: str) -> None:
    put(img, text, MARGIN, TITLE_Y, 32, C.WHITE, kind="light")


def params(img, rows: list) -> None:
    """Left column of `name  value` rows under the title, values aligned."""
    width = max((len(k) for k, _ in rows), default=0)
    y = TITLE_Y + 56
    for k, v in rows:
        put(img, f"{k:<{width}}", MARGIN, y, PARAM_SIZE, C.WHITE, kind="light")
        put(img, str(v), MARGIN + int(width * PARAM_SIZE * 0.55) + 18, y, PARAM_SIZE, C.WHITE, kind="light")
        y += PARAM_SIZE + 6


def readouts(img, rows: list) -> None:
    """Right column of `+ KEY:value` lines."""
    y = TITLE_Y + 56
    for row in rows:
        put(img, f"+ {row}", img.shape[1] - MARGIN, y, PARAM_SIZE, C.WHITE, kind="sans", align="right")
        y += PARAM_SIZE + 12


def hint(img, text: str) -> None:
    put(img, text, MARGIN, img.shape[0] - 36, 12, C.SOFT, kind="light")
