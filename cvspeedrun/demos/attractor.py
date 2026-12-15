"""Live Lorenz attractor in a 3D axis box, posed by your hands.

The ODE is integrated with RK4 every frame; the trail is a ring buffer drawn in a
cyan -> violet gradient (old -> new) with a soft additive glow. The view is a rotation
+ scale + centre that the demo sets from hand tracking.
"""
from dataclasses import dataclass

import cv2
import numpy as np

from ..text import put

AA = cv2.LINE_AA
SIGMA, RHO, BETA = 10.0, 28.0, 8.0 / 3.0
RHO_RANGE = (12.0, 38.0)    # below ~24.7 the butterfly collapses into a stable spiral
DT = 0.005
STEPS_PER_FRAME = 10
MAX_STEPS = 40
TRAIL = 6000
TWIN_TRAIL = 3000
TWIN_OFFSET = 1e-3          # the butterfly: how far apart the twin starts
TWIN_LIFE = 15.0            # seconds
TRACERS = 3
CHUNKS = 48                 # colour bands along the trail (one polyline each)
BOUNDS = np.array([[-22, 22], [-28, 28], [0, 52]], np.float32)  # x, y, z data range
OLD = np.array([200, 170, 60], np.float32)     # BGR teal-cyan
NEW = np.array([245, 90, 200], np.float32)     # BGR violet-magenta
TWIN_OLD = np.array([40, 110, 170], np.float32)  # BGR dim gold
TWIN_NEW = np.array([150, 225, 255], np.float32)  # BGR bright gold-white
GRID = (70, 70, 70)
EDGE = (110, 110, 110)
HELD_EDGE = (40, 120, 255)  # orange while the movement hand holds it
PARAMS = {"sigma": SIGMA, "beta": round(BETA, 3), "dt": DT, "points": TRAIL, "integrator": "rk4"}


def lorenz(s: np.ndarray, rho: float = RHO) -> np.ndarray:
    x, y, z = s[..., 0], s[..., 1], s[..., 2]
    return np.stack([SIGMA * (y - x), x * (rho - z) - y, x * y - BETA * z], axis=-1)


def rk4(s: np.ndarray, h: float, rho: float = RHO) -> np.ndarray:
    k1 = lorenz(s, rho)
    k2 = lorenz(s + k1 * h / 2, rho)
    k3 = lorenz(s + k2 * h / 2, rho)
    k4 = lorenz(s + k3 * h, rho)
    return s + (k1 + 2 * k2 + 2 * k3 + k4) * h / 6


def rotation(yaw: float, pitch: float, roll: float = 0.0) -> np.ndarray:
    cy, sy, cp, sp, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], np.float32)
    rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]], np.float32)
    rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]], np.float32)
    return rz @ rx @ ry


@dataclass(frozen=True)
class View:
    cx: float
    cy: float
    scale: float          # px per normalised unit
    rot: np.ndarray       # 3x3


def _normalise(p: np.ndarray) -> np.ndarray:
    """Data coords -> [-1, 1] box, with z (height) mapped to screen-up."""
    n = (p - BOUNDS[:, 0]) / (BOUNDS[:, 1] - BOUNDS[:, 0]) * 2 - 1
    return np.stack([n[..., 0], -n[..., 2], n[..., 1]], axis=-1)  # x right, z up, y into screen


def project(view: View, p_norm: np.ndarray) -> np.ndarray:
    q = p_norm @ view.rot.T
    persp = 1.0 / (1.0 + q[..., 2] * 0.07)
    return np.stack([view.cx + q[..., 0] * view.scale * persp, view.cy + q[..., 1] * view.scale * persp], axis=-1)


def _gradient_polyline(layer, pts: np.ndarray, old: np.ndarray, new: np.ndarray) -> None:
    if len(pts) < 2:
        return
    chunks = max(1, min(CHUNKS, len(pts) // 20))
    for i, idx in enumerate(np.array_split(np.arange(len(pts)), chunks)):
        t = (i + 1) / chunks
        col = tuple(int(c) for c in (old * (1 - t) + new * t) * (0.35 + 0.65 * t))
        cv2.polylines(layer, [pts[max(idx[0] - 1, 0):idx[-1] + 1]], False, col, 1, AA)


class Attractor:
    def __init__(self) -> None:
        s = np.array([1.0, 1.0, 20.0], np.float32)
        warm = []
        for _ in range(TRAIL):  # pre-roll so the shape is there from the first frame
            s = rk4(s, DT)
            warm.append(s)
        self.trail = np.array(warm, np.float32)
        self.tracers = self.trail[np.linspace(TRAIL // 3, TRAIL - 1, TRACERS).astype(int)].copy()
        self.rho = RHO
        self.twin = None          # trail of the butterfly-effect twin
        self.twin_age = 0.0
        self._acc = 0.0

    def spawn_twin(self) -> None:
        self.twin = (self.trail[-1] + np.array([TWIN_OFFSET, 0, 0], np.float32))[None]
        self.twin_age = 0.0

    @property
    def divergence(self) -> float | None:
        return None if self.twin is None else float(np.linalg.norm(self.twin[-1] - self.trail[-1]))

    def step(self, speed: float, dt: float) -> None:
        self._acc += STEPS_PER_FRAME * max(speed, 0.0)
        n = min(int(self._acc), MAX_STEPS)
        self._acc -= int(self._acc)
        if self.twin is not None:
            self.twin_age += dt
            if self.twin_age > TWIN_LIFE:
                self.twin = None
        if n == 0:
            return
        s, t, new, new_t = self.trail[-1], None if self.twin is None else self.twin[-1], [], []
        for _ in range(n):
            s = rk4(s, DT, self.rho)
            new.append(s)
            if t is not None:
                t = rk4(t, DT, self.rho)
                new_t.append(t)
        self.trail = np.concatenate([self.trail[n:], np.array(new, np.float32)])
        if t is not None:
            self.twin = np.concatenate([self.twin, np.array(new_t, np.float32)])[-TWIN_TRAIL:]
        for _ in range(n):
            self.tracers = rk4(self.tracers, DT, self.rho)

    def _box(self, img, view: View, held: bool) -> None:
        c = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], np.float32)
        pc = project(view, c).astype(np.int32)
        edges = [(0, 1), (0, 2), (0, 4), (1, 3), (1, 5), (2, 3), (2, 6), (3, 7), (4, 5), (4, 6), (5, 7), (6, 7)]
        for a, b in edges:
            cv2.line(img, tuple(pc[a]), tuple(pc[b]), HELD_EDGE if held else EDGE, 1, AA)
        for t in np.linspace(-1, 1, 9)[1:-1]:  # faint grid on the floor (screen-down face)
            for a, b in (((t, 1, -1), (t, 1, 1)), ((-1, 1, t), (1, 1, t))):
                pa, pb = project(view, np.array([a, b], np.float32)).astype(np.int32)
                cv2.line(img, tuple(pa), tuple(pb), GRID, 1, AA)
        for i, v in enumerate(np.linspace(BOUNDS[2, 0], BOUNDS[2, 1], 6)):  # height ticks
            p = project(view, np.array([[1, 1 - 2 * i / 5, -1]], np.float32))[0]
            put(img, f"{v:.0f}", p[0] + 10, p[1] - 7, 11, (150, 150, 150), kind="light")
        for i, v in enumerate(np.linspace(BOUNDS[0, 0], BOUNDS[0, 1], 5)):  # x ticks
            p = project(view, np.array([[-1 + 2 * i / 4, 1, 1]], np.float32))[0]
            put(img, f"{v:.0f}", p[0], p[1] + 8, 11, (150, 150, 150), kind="light", align="center")

    def draw(self, img: np.ndarray, view: View, held: bool = False) -> None:
        self._box(img, view, held)
        layer = np.zeros_like(img)
        _gradient_polyline(layer, project(view, _normalise(self.trail)).astype(np.int32), OLD, NEW)
        heads = [self.trail[-1:], self.tracers]
        if self.twin is not None:
            _gradient_polyline(layer, project(view, _normalise(self.twin)).astype(np.int32), TWIN_OLD, TWIN_NEW)
            a, b = project(view, _normalise(np.vstack([self.trail[-1], self.twin[-1]]))).astype(np.int32)
            cv2.line(layer, tuple(a), tuple(b), (200, 200, 200), 1, AA)
            cv2.circle(layer, tuple(b), 4, tuple(int(c) for c in TWIN_NEW), -1, AA)
        pts = project(view, _normalise(np.vstack(heads))).astype(np.int32)
        for i, h in enumerate(pts):
            cv2.circle(layer, tuple(h), 4 if i == 0 else 3, (255, 230, 160) if i else (255, 200, 255), -1, AA)
        gain = 1.0 if held else 0.85
        cv2.add(img, cv2.GaussianBlur(layer, (0, 0), 2.5), dst=img)
        cv2.addWeighted(img, 1.0, layer, gain, 0, dst=img)
        if self.twin is not None:
            a, b = project(view, _normalise(np.vstack([self.trail[-1], self.twin[-1]])))
            mid = (a + b) / 2
            put(img, f"\u0394 {self.divergence:.3f}", mid[0], mid[1] - 20, 12, (255, 255, 255), kind="sans", align="center")
