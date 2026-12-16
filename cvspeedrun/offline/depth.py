"""Pre-process a clip into flicker-free depth (MiDaS small on the Neural Engine, one frame at a time).

Memory-light by design: one frame in memory at a time; raw depth is streamed to a disk memmap.
Because the whole clip is available, depth is then
  - smoothed over time with a Gaussian across neighbouring frames (kills flicker), and
  - normalised with one percentile range for the whole clip (colours never pump).
Output: cache/depth_<stem>.npy (uint8, frames x 256 x 256), read by demos/depth_video.py.
"""
import sys
import time
from pathlib import Path

import cv2
import numpy as np

from .. import config as C
from ..models import ensure
from ..vision.depth import MEAN, STD, _backend

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "cache"
TIME_SIGMA = 2.0       # frames
SIZE = C.DEPTH_INPUT


def cache_path(video: Path) -> Path:
    return CACHE / f"depth_{video.stem}.npy"


def _infer(run, bgr: np.ndarray) -> np.ndarray:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    x = cv2.resize(rgb, (SIZE, SIZE), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    x = ((x - MEAN) / STD).transpose(2, 0, 1)[None]
    return run(np.ascontiguousarray(x, dtype=np.float32)).reshape(SIZE, SIZE)


def _time_smooth(raw: np.memmap) -> np.ndarray:
    """Gaussian blur along the time axis, one output frame at a time (low memory)."""
    n = raw.shape[0]
    r = int(TIME_SIGMA * 3)
    w = np.exp(-0.5 * (np.arange(-r, r + 1) / TIME_SIGMA) ** 2).astype(np.float32)
    out = np.empty((n, SIZE, SIZE), np.float16)
    for i in range(n):
        lo, hi = max(0, i - r), min(n, i + r + 1)
        k = w[lo - i + r:hi - i + r]
        out[i] = np.tensordot(k / k.sum(), raw[lo:hi].astype(np.float32), axes=1)
    return out


def depth_video_path(video: Path) -> Path:
    return CACHE / f"depth_{video.stem}_depth.mp4"


def export_video(video: Path) -> Path:
    """Write the cached depth as a greyscale mp4 matching the source size/fps (for TouchDesigner)."""
    depth = np.load(cache_path(video), mmap_mode="r")
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    out = depth_video_path(video)
    writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    if not writer.isOpened():
        raise SystemExit(f"could not write {out}")
    for d in depth:
        up = cv2.resize(np.asarray(d), (w, h), interpolation=cv2.INTER_CUBIC)
        writer.write(cv2.cvtColor(up, cv2.COLOR_GRAY2BGR))
    writer.release()
    return out


def process(video: Path) -> Path:
    run, backend = _backend(str(ensure("depth")))
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise SystemExit(f"could not open {video}")
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    CACHE.mkdir(exist_ok=True)
    tmp = CACHE / f"depth_{video.stem}.raw"
    raw = np.lib.format.open_memmap(tmp, mode="w+", dtype=np.float16, shape=(n, SIZE, SIZE))
    t0, i = time.perf_counter(), 0
    while i < n:
        ok, frame = cap.read()
        if not ok:
            break
        raw[i] = _infer(run, frame)
        i += 1
        print(f"\rdepth ({backend}): frame {i}/{n}  {i / (time.perf_counter() - t0):.0f} fps", end="", flush=True)
    print()
    raw = raw[:i]
    smooth = _time_smooth(raw)
    sample = smooth[:: max(1, i // 60)].astype(np.float32)
    lo, hi = np.percentile(sample, (2, 98))
    path = cache_path(video)
    out = np.lib.format.open_memmap(path, mode="w+", dtype=np.uint8, shape=smooth.shape)
    for j in range(len(smooth)):  # frame by frame to keep memory flat
        out[j] = np.clip((smooth[j].astype(np.float32) - lo) / max(hi - lo, 1e-6) * 255, 0, 255)
    out.flush()
    del out
    del raw
    tmp.unlink(missing_ok=True)
    print("depth video", export_video(video))
    return path


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m cvspeedrun.offline.depth <video>")
    print("saved", process(Path(sys.argv[1])))
