"""A 'lens' spanned by both hands' thumbs and index fingers that shows the scene through an effect.

Effects run only on the lens's bounding box (crop), so they stay cheap. All are bold, posterized,
animated colour treatments: each takes (crop_bgr, t seconds, depth_crop or None) -> BGR crop.
"""
import cv2
import numpy as np

from .. import config as C
from ..text import put

AA = cv2.LINE_AA
THUMB, INDEX = 4, 8

# vivid palette (BGR): magenta, orange, yellow, green, cyan, blue
ACID = np.array([[200, 40, 255], [30, 120, 255], [40, 230, 255], [80, 255, 60], [255, 230, 40], [255, 80, 40]], np.uint8)
DITHER = np.array([[60, 20, 30], [170, 40, 220], [40, 140, 255], [200, 245, 255]], np.uint8)  # navy, magenta, orange, cream
BAYER = (np.array([[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26],
                   [12, 44, 4, 36, 14, 46, 6, 38], [60, 28, 52, 20, 62, 30, 54, 22],
                   [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
                   [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]], np.float32) + 0.5) / 64
_clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(6, 6))


def _gray(crop):
    return _clahe.apply(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY))


def _outline(gray, thick=2):
    e = cv2.Canny(cv2.GaussianBlur(gray, (0, 0), 1.4), 60, 140)
    return cv2.dilate(e, np.ones((thick, thick), np.uint8)) > 0


_GRAIN = np.random.default_rng(1).normal(0, 14, (1024, 1536)).astype(np.int16)  # reused film grain


def _acid(crop, t, _):
    gray = _gray(crop)
    h, w = gray.shape
    oy, ox = int(t * 997) % (1024 - min(h, 1023)), int(t * 613) % (1536 - min(w, 1535))
    noisy = gray.astype(np.int16) + _GRAIN[oy:oy + h, ox:ox + w]
    level = np.clip(noisy * len(ACID) // 256, 0, len(ACID) - 1)
    out = ACID[(level.astype(np.int32) + int(t * 2.5) % len(ACID)) % len(ACID)]
    out[_outline(gray)] = (10, 10, 10)
    return out


def _dither(crop, t, _):
    small = cv2.resize(crop, (max(crop.shape[1] // 4, 1), max(crop.shape[0] // 4, 1)), interpolation=cv2.INTER_AREA)
    g = _gray(small).astype(np.float32) / 255
    h, w = g.shape
    thresh = np.tile(BAYER, (h // 8 + 1, w // 8 + 1))[:h, :w]
    level = np.clip((g * (len(DITHER) - 1) + thresh - 0.5).round(), 0, len(DITHER) - 1).astype(np.int32)
    out = DITHER[level]
    return cv2.resize(out, (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_NEAREST)


def _glitch(crop, t, _):
    post = cv2.convertScaleAbs((crop // 86 * 86 + 40).astype(np.uint8), alpha=1.25)
    b, g, r = cv2.split(post)
    shift = 6 + int(4 * np.sin(t * 9))
    out = cv2.merge([np.roll(b, -shift, axis=1), g, np.roll(r, shift, axis=1)])
    rng = np.random.default_rng(int(t * 12))
    h = out.shape[0]
    for _ in range(6):  # jumping row blocks
        y = int(rng.integers(0, max(h - 8, 1)))
        bh = int(rng.integers(4, 24))
        out[y:y + bh] = np.roll(out[y:y + bh], int(rng.integers(-40, 40)), axis=1)
    out[::3] = (out[::3] * 0.6).astype(np.uint8)  # scanlines
    return out


def _neon(crop, t, _):
    e = _outline(_gray(crop), 2)
    h, w = e.shape
    hue = ((np.arange(w)[None, :] / max(w, 1) * 180 + t * 60 + np.arange(h)[:, None] * 0.3) % 180).astype(np.uint8)
    hsv = cv2.merge([hue, np.full((h, w), 255, np.uint8), e.astype(np.uint8) * 255])
    lines = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    glow = cv2.GaussianBlur(lines, (0, 0), 4)
    return cv2.add(cv2.add(lines, glow), cv2.add(glow, (crop * 0.12).astype(np.uint8)))


def _depth(crop, t, depth):
    if depth is None:
        return _acid(crop, t, None)
    bands = 9
    level = np.clip(cv2.GaussianBlur(depth, (0, 0), 2) * bands, 0, bands - 1).astype(np.int32)
    pal = cv2.applyColorMap(np.linspace(0, 255, bands).astype(np.uint8)[:, None], cv2.COLORMAP_TURBO)[:, 0]
    out = pal[level].copy()
    contour = cv2.morphologyEx(level.astype(np.uint8), cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
    out[contour] = (255, 255, 255)
    return out


EFFECTS = [("acid", _acid), ("dither", _dither), ("glitch", _glitch), ("neon", _neon), ("depth contours", _depth)]


def lens_corners(hands) -> np.ndarray | None:
    """Raw (4, 2) corners from both hands' index + thumb tips, or None without two hands."""
    if len(hands) < 2:
        return None
    a, b = sorted(hands[:2], key=lambda h: h.px[0][0])
    return np.array([a.px[INDEX], b.px[INDEX], b.px[THUMB], a.px[THUMB]], np.float32)


def as_quad(corners: np.ndarray) -> np.ndarray | None:
    hull = cv2.convexHull(corners.astype(np.float32)).reshape(-1, 2)
    return hull if len(hull) >= 3 and cv2.contourArea(hull) > 600 else None


def _corner_marks(img, quad, length=16):
    n = len(quad)
    for i in range(n):
        p, prev, nxt = quad[i], quad[i - 1], quad[(i + 1) % n]
        for q in (prev, nxt):
            d = q - p
            d = d / (np.linalg.norm(d) + 1e-6) * length
            cv2.line(img, tuple(p.astype(int)), tuple((p + d).astype(int)), C.WHITE, 2, AA)


def _depth_crop(ctx, box):
    d = ctx.depth()
    if d is None:
        return None
    x, y, w, h = box
    full = cv2.resize(d, (ctx.w, ctx.h), interpolation=cv2.INTER_LINEAR)
    return full[y:y + h, x:x + w]


def apply_lens(img: np.ndarray, ctx, quad: np.ndarray, effect: int) -> None:
    x, y, w, h = cv2.boundingRect(quad.astype(np.int32))
    x, y = max(x, 0), max(y, 0)
    w, h = min(w, img.shape[1] - x), min(h, img.shape[0] - y)
    if w < 4 or h < 4:
        return
    name, fn = EFFECTS[effect]
    crop = ctx.frame[y:y + h, x:x + w]
    fx = fn(crop, ctx.now, _depth_crop(ctx, (x, y, w, h)) if name.startswith("depth") else None)
    mask = np.zeros((h, w), np.uint8)
    cv2.fillPoly(mask, [(quad - (x, y)).astype(np.int32)], 255)
    np.copyto(img[y:y + h, x:x + w], fx, where=(mask > 0)[..., None])  # the white outline hides the hard edge
    cv2.polylines(img, [quad.astype(np.int32)], True, C.WHITE, 1, AA)
    _corner_marks(img, quad)
    top = quad[np.argmin(quad[:, 1])]
    put(img, f"LENS  {name.upper()}", top[0], top[1] - 26, 13, C.WHITE, kind="sans", align="center")
