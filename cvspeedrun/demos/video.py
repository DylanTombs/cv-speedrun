"""Looping, wall-clock-synced video playback for the pre-processed demos."""
from pathlib import Path

import cv2
import numpy as np

from .. import ui


class VideoPlayer:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.cap = cv2.VideoCapture(str(path))
        if not self.cap.isOpened():
            raise RuntimeError(f"could not open {path}")
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 25.0
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.start = None
        self.index = -1
        self.frame = None
        self.paused_at = None

    def toggle_pause(self, now: float) -> None:
        if self.paused_at is None:
            self.paused_at = now
        else:
            self.start += now - self.paused_at
            self.paused_at = None

    def read(self, now: float) -> tuple:
        """(frame index, BGR frame at native size) for the current wall-clock time."""
        if self.start is None:
            self.start = now
        t = (self.paused_at if self.paused_at is not None else now) - self.start
        target = int(t * self.fps) % max(self.n, 1)
        if target < self.index:  # looped
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            self.index = -1
        while self.index < target:
            ok, frame = self.cap.read()
            if not ok:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                self.index, self.start = -1, now
                return self.read(now)
            self.index += 1
            self.frame = frame
        return self.index, self.frame

    def close(self) -> None:
        self.cap.release()


def fit(frame: np.ndarray, w: int, h: int) -> tuple:
    """Letterbox to (w, h). Returns (image, scale, x offset, y offset)."""
    fh, fw = frame.shape[:2]
    s = min(w / fw, h / fh)
    nw, nh = int(fw * s), int(fh * s)
    out = np.zeros((h, w, 3), np.uint8)
    x, y = (w - nw) // 2, (h - nh) // 2
    out[y:y + nh, x:x + nw] = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_AREA)
    return out, s, x, y


def missing(ctx, title: str, lines: list) -> np.ndarray:
    img = np.zeros((ctx.h, ctx.w, 3), np.uint8)
    ui.title(img, title)
    ui.params(img, [(f"{i + 1}", line) for i, line in enumerate(lines)])
    return img
