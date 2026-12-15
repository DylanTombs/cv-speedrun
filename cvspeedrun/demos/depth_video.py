"""Demo: flicker-free depth of a pre-processed clip (videos/depth.mp4), shown as a sweeping split."""
import cv2
import numpy as np

from .. import config as C
from .. import ui
from ..offline.depth import TIME_SIGMA, cache_path
from ..offline.prepare import find_video
from .video import VideoPlayer, fit, missing

AA = cv2.LINE_AA
VIEWS = ("split", "depth", "original")


class DepthVideoDemo:
    name = "depth"
    hint = "v view   space pause"

    def __init__(self) -> None:
        self.view = 0
        self.player = self.depth = None
        self.error = None

    def _load(self):
        video = find_video("depth")
        if video is None or not cache_path(video).exists():
            self.error = ["put a clip at videos/depth.mp4", "run  ./run prepare depth", "restart the app"]
            return
        self.player = VideoPlayer(video)
        self.depth = np.load(cache_path(video), mmap_mode="r")

    def on_key(self, k: int) -> bool:
        if k in (ord("v"), ord("V")):
            self.view = (self.view + 1) % len(VIEWS)
            return True
        if k == ord(" ") and self.player:
            self.player.toggle_pause(self._now)
            return True
        return False

    def _depth_img(self, i: int, size: tuple) -> np.ndarray:
        d = self.depth[min(i, len(self.depth) - 1)]
        up = cv2.resize(d, size, interpolation=cv2.INTER_CUBIC)
        return cv2.applyColorMap(up, cv2.COLORMAP_TURBO)

    def process(self, ctx) -> np.ndarray:
        self._now = ctx.now
        if self.player is None and self.error is None:
            self._load()
        if self.error:
            return missing(ctx, "Monocular Depth Estimation", self.error)
        i, frame = self.player.read(ctx.now)
        view = VIEWS[self.view]
        base = frame
        if view != "original":
            heat = self._depth_img(i, (frame.shape[1], frame.shape[0]))
            if view == "depth":
                base = heat
            else:  # split: depth on the right of a slowly sweeping divider
                w = frame.shape[1]
                x = int(w * (0.5 + 0.35 * np.sin(ctx.now * 0.6)))
                base = frame.copy()
                base[:, x:] = heat[:, x:]
        img, s, ox, oy = fit(base, ctx.w, ctx.h)
        if view == "split":
            x = ox + int((frame.shape[1] * (0.5 + 0.35 * np.sin(ctx.now * 0.6))) * s)
            cv2.line(img, (x, oy), (x, ctx.h - oy), C.WHITE, 1, AA)
        if ctx.show_text:
            ui.title(img, "Monocular Depth Estimation")
            ui.params(img, [("model", "midas small"), ("runtime", "neural engine"), ("temporal smoothing", f"gaussian {TIME_SIGMA:.0f} fr"),
                            ("normalisation", "clip-wide"), ("view", view)])
            ui.readouts(img, [f"FRAME:{i + 1}/{self.player.n}", f"FPS:{self.player.fps:.0f}"])
        return img
