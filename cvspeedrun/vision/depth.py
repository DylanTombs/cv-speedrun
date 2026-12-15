"""Monocular depth (MiDaS small) on a background thread.

Runs on the Apple Neural Engine via onnxruntime + CoreML (~9 ms) so depth keeps up with
the camera; falls back to OpenCV DNN on CPU (~60 ms) if CoreML is unavailable.

submit() hands over the newest frame; latest() returns the newest depth map
(float32, 0 = far, 1 = near, at model resolution) without ever blocking the render loop.
"""
import threading
import time

import cv2
import numpy as np

from .. import config as C
from ..models import ensure

MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)
RANGE_EASE = 0.03   # how fast the colour range adapts (low = stable colours)
MAP_EASE = 0.6      # per-inference blend; inference is now per camera frame, so this is ~1 frame of lag


def _backend(path: str):
    """Returns (run(x) -> raw depth, name). Prefers CoreML; falls back to OpenCV DNN."""
    try:
        import onnxruntime as ort
        ort.set_default_logger_severity(3)  # hide CoreML partition warnings
        sess = ort.InferenceSession(path, providers=["CoreMLExecutionProvider", "CPUExecutionProvider"])
        name = sess.get_inputs()[0].name
        return (lambda x: sess.run(None, {name: x})[0]), "coreml"
    except Exception as err:  # missing package or provider: keep working on CPU
        print(f"depth: CoreML unavailable ({err}); using OpenCV DNN on CPU")
    net = cv2.dnn.readNetFromONNX(path)

    def run(x):
        net.setInput(x)
        return net.forward()
    return run, "cpu"


class DepthWorker:
    def __init__(self) -> None:
        self._run, self.backend = _backend(str(ensure("depth")))
        self._cond = threading.Condition()
        self._frame, self._depth, self._error = None, None, None
        self._lo = self._hi = None
        self.ms = 0.0
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def submit(self, rgb: np.ndarray) -> None:
        with self._cond:
            self._frame = rgb
            self._cond.notify()

    def latest(self):
        if self._error:
            raise RuntimeError(f"depth model failed: {self._error}")
        return self._depth

    def _infer(self, rgb: np.ndarray) -> np.ndarray:
        x = cv2.resize(rgb, (C.DEPTH_INPUT, C.DEPTH_INPUT), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
        x = ((x - MEAN) / STD).transpose(2, 0, 1)[None]
        raw = self._run(np.ascontiguousarray(x, dtype=np.float32)).reshape(C.DEPTH_INPUT, C.DEPTH_INPUT)
        lo, hi = np.percentile(raw, (2, 98))
        # slow-moving normalisation range so colours don't pump frame to frame
        self._lo = lo if self._lo is None else self._lo + (lo - self._lo) * RANGE_EASE
        self._hi = hi if self._hi is None else self._hi + (hi - self._hi) * RANGE_EASE
        fresh = np.clip((raw - self._lo) / max(self._hi - self._lo, 1e-6), 0, 1).astype(np.float32)
        fresh = cv2.bilateralFilter(fresh, 7, 0.08, 5)
        prev = self._depth
        # light temporal blend: removes per-frame shimmer without visible trailing
        return fresh if prev is None else prev + (fresh - prev) * MAP_EASE

    def _loop(self) -> None:
        while self._running:
            with self._cond:
                self._cond.wait_for(lambda: self._frame is not None or not self._running, timeout=0.5)
                rgb, self._frame = self._frame, None
            if rgb is None:
                continue
            try:
                t = time.perf_counter()
                self._depth = self._infer(rgb)
                self.ms = (time.perf_counter() - t) * 1000
            except Exception as err:  # surface model errors on the main thread
                self._error = err
                return

    def stop(self) -> None:
        self._running = False
        with self._cond:
            self._cond.notify()
        self._thread.join(timeout=1.0)


def colourise(depth: np.ndarray, size: tuple) -> np.ndarray:
    """Depth -> BGR heat map (near = warm, far = cool) at the given (w, h)."""
    up = cv2.resize(depth, size, interpolation=cv2.INTER_CUBIC)
    return cv2.applyColorMap((np.clip(up, 0, 1) * 255).astype(np.uint8), cv2.COLORMAP_TURBO)


def warm_mono(depth: np.ndarray, size: tuple) -> np.ndarray:
    """Depth as a warm monochrome: near = bright gold-white, far = black."""
    up = np.clip(cv2.resize(depth, size, interpolation=cv2.INTER_CUBIC), 0, 1)[..., None]
    tint = np.array([150, 215, 255], np.float32)
    return (up ** 1.4 * tint).astype(np.uint8)
