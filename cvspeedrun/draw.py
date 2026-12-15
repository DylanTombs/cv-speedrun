"""Shared drawing: hand skeletons and small helpers."""
import cv2
import numpy as np

from . import config as C
from .vision.hands import FINGERS, PALM

AA = cv2.LINE_AA
INDEX_TIP = 8
BONES = PALM + [(f[i], f[i + 1]) for f in FINGERS for i in range(3)]
TIPS = {f[-1] for f in FINGERS}


def _p(a) -> tuple:
    return int(a[0]), int(a[1])


def skeleton(img: np.ndarray, hand, accent_tip: bool = True) -> None:
    """One clean style: thin light bones, small white joints, accent ring on the index tip."""
    px = hand.px
    for a, b in BONES:
        cv2.line(img, _p(px[a]), _p(px[b]), C.BONE, 1, AA)
    for i, p in enumerate(px):
        cv2.circle(img, _p(p), 4 if i in TIPS else 3, C.WHITE, -1, AA)
    if accent_tip:
        cv2.circle(img, _p(px[INDEX_TIP]), 9, C.ACCENT, 1, AA)


def darken(img: np.ndarray, amount: float = 0.25) -> np.ndarray:
    return cv2.convertScaleAbs(img, alpha=1 - amount, beta=0)
