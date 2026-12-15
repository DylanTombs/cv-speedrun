"""Main loop: one window, keys 1-3 switch demos. Models load lazily on first use."""
import time

import cv2
import numpy as np

from . import config as C
from .camera import HELP, FrameGrabber, open_camera
from .demos.depth_video import DepthVideoDemo
from .demos.football import FootballDemo
from .demos.hands_demo import HandsDemo
from . import ui

QUIT = {ord("q"), ord("Q"), 27}


class Context:
    """Per-frame data plus lazily created, shared vision services."""

    def __init__(self) -> None:
        self._hand = self._depth = None
        self.show_text = True
        self.t0 = time.perf_counter()

    def begin(self, frame: np.ndarray, now: float, dt: float) -> None:
        self.frame, self.now, self.dt = frame, now, dt
        self.h, self.w = frame.shape[:2]
        self.ts = int((now - self.t0) * 1000)
        self._rgb = self._hands = None
        self._depth_sent = False

    @property
    def rgb(self) -> np.ndarray:
        if self._rgb is None:
            self._rgb = np.ascontiguousarray(cv2.cvtColor(self.frame, cv2.COLOR_BGR2RGB))
        return self._rgb

    def hands(self) -> list:
        if self._hands is None:
            if self._hand is None:
                from .vision.hands import HandTracker
                self._hand = HandTracker()
            self._hands = self._hand.detect(self.rgb, self.ts)
        return self._hands

    def depth(self):
        if self._depth is None:
            from .vision.depth import DepthWorker
            self._depth = DepthWorker()
        if not self._depth_sent:
            self._depth.submit(self.rgb)
            self._depth_sent = True
        return self._depth.latest()

    def depth_ms(self) -> float:
        return self._depth.ms if self._depth else 0.0

    def close(self) -> None:
        if self._hand is not None:
            self._hand.close()
        if self._depth is not None:
            self._depth.stop()


def _label(img, ctx, index, demo) -> None:
    if ctx.show_text:
        ui.hint(img, f"1-3 demo   {demo.hint}   h hide text   f fullscreen   q quit")


def _toggle_fullscreen() -> None:
    full = cv2.getWindowProperty(C.WINDOW, cv2.WND_PROP_FULLSCREEN) == cv2.WINDOW_FULLSCREEN
    cv2.setWindowProperty(C.WINDOW, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_NORMAL if full else cv2.WINDOW_FULLSCREEN)


def _handle_key(key, ctx, demos, current) -> int | None:
    """Returns the new demo index, or None to quit."""
    if key in QUIT or cv2.getWindowProperty(C.WINDOW, cv2.WND_PROP_VISIBLE) < 1:
        return None
    if ord("1") <= key < ord("1") + len(demos):
        return key - ord("1")
    if key in (ord("h"), ord("H")):
        ctx.show_text = not ctx.show_text
    elif key in (ord("f"), ord("F")):
        _toggle_fullscreen()
    elif key != 255:
        demos[current].on_key(key)
    return current


def run() -> None:
    cap = open_camera()
    grabber = FrameGrabber(cap)
    ctx = Context()
    demos = [FootballDemo(), DepthVideoDemo(), HandsDemo()]
    current = 0
    try:
        cv2.namedWindow(C.WINDOW, cv2.WINDOW_NORMAL)
        cv2.setWindowProperty(C.WINDOW, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        print("CV Speedrun running. 1-3 switch demo, H hide text, F fullscreen, Q quit.")
        seq, last = 0, time.perf_counter()
        while True:
            seq, raw = grabber.next(seq)
            now = time.perf_counter()
            ctx.begin(cv2.flip(raw, 1), now, min(0.05, now - last))
            last = now
            img = demos[current].process(ctx)
            _label(img, ctx, current, demos[current])
            cv2.imshow(C.WINDOW, img)
            current = _handle_key(cv2.waitKey(1) & 0xFF, ctx, demos, current)
            if current is None:
                return
    except RuntimeError as err:
        raise SystemExit(f"{HELP} ({err})")
    finally:
        grabber.stop()
        cap.release()
        ctx.close()
        cv2.destroyAllWindows()
