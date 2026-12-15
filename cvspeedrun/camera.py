"""Camera on a background thread that only ever keeps the newest frame (low latency)."""
import threading
import time

import cv2

from . import config as C

HELP = ("Couldn't read the camera. On macOS: System Settings > Privacy & Security > Camera, "
        "turn on your terminal app, then run again.")


def open_camera() -> cv2.VideoCapture:
    cap = cv2.VideoCapture(C.CAMERA_INDEX)
    if not cap.isOpened():
        raise SystemExit(HELP)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, C.CAM_W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, C.CAM_H)
    cap.set(cv2.CAP_PROP_FPS, 60)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap


class FrameGrabber:
    def __init__(self, cap: cv2.VideoCapture) -> None:
        self._cap = cap
        self._cond = threading.Condition()
        self._frame, self._seq, self._error, self._running = None, 0, None, True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        misses = 0
        while self._running:
            ok, frame = self._cap.read()
            if not ok or frame is None:
                misses += 1
                if misses > 60:
                    with self._cond:
                        self._error = "camera stopped sending frames"
                        self._cond.notify_all()
                    return
                time.sleep(0.01)
                continue
            misses = 0
            with self._cond:
                self._frame, self._seq = frame, self._seq + 1
                self._cond.notify_all()

    def next(self, last_seq: int, timeout: float = 2.0):
        """Block until a frame newer than last_seq arrives; returns (seq, frame)."""
        with self._cond:
            self._cond.wait_for(lambda: self._seq > last_seq or self._error, timeout=timeout)
            if self._error or self._seq <= last_seq:
                raise RuntimeError(self._error or "timed out waiting for the camera")
            return self._seq, self._frame

    def stop(self) -> None:
        self._running = False
        self._thread.join(timeout=1.0)
