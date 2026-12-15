"""Direct one-hand 3D manipulation (no pinch needed), plus a two-hand 'handle bar'.

One open hand holds the object. Everything is relative to the moment it grabbed (a clutch):
  move hand            -> object moves with the palm
  pull toward camera   -> zoom in   (apparent palm size ratio, amplified)
  twist like a knob    -> roll      (2D wrist -> middle-knuckle angle, amplified)
  turn palm left/right -> yaw       (palm 'right' axis in world landmarks, amplified)
Two open hands = handle bar (Song et al., CHI 2012): distance -> scale, bar angle -> roll.
A fist lets go; the object keeps the angular velocity it had (throw), then settles.
"""
from dataclasses import dataclass

import numpy as np

from ..vision.smooth import OneEuro

ROLL_GAIN = 1.3
YAW_GAIN = 1.4
ZOOM_POWER = 1.0            # scale ~ (palm size ratio) ** ZOOM_POWER (1 = direct, no amplification)
ZOOM_DEADZONE = 0.06        # ignore palm-size changes under 6% (tracking noise)
ANGLE_DEADZONE = np.radians(5)
THROW_MIN = 1.2             # rad/s: slower releases just stop instead of drifting
FIST_CURL = 1.25            # mean fingertip-wrist / palm length below this = fist
INERTIA_DAMP = 0.93
MAX_SPIN = 6.0
IDLE_SPIN = np.zeros(3, np.float32)        # no auto-rotation: it only moves when you move it
SCALE_RANGE = (70.0, 600.0)


def _deadzone(x: float, dz: float) -> float:
    """Soft dead zone: 0 inside +-dz, continuous outside (no jump at the edge)."""
    return float(np.sign(x) * max(abs(x) - dz, 0.0))


def _wrap(a: float) -> float:
    return (a + np.pi) % (2 * np.pi) - np.pi


def _axis_angle(r: np.ndarray) -> np.ndarray:
    angle = float(np.arccos(np.clip((np.trace(r) - 1) / 2, -1, 1)))
    if angle < 1e-5:
        return np.zeros(3, np.float32)
    axis = np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]], np.float32)
    return axis / (2 * np.sin(angle)) * angle


def _exp(v: np.ndarray) -> np.ndarray:
    angle = float(np.linalg.norm(v))
    if angle < 1e-8:
        return np.eye(3, dtype=np.float32)
    k = v / angle
    kx = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]], np.float32)
    return (np.eye(3) + np.sin(angle) * kx + (1 - np.cos(angle)) * kx @ kx).astype(np.float32)


def _orthonormal(m: np.ndarray) -> np.ndarray:
    u, _, vt = np.linalg.svd(m)
    return (u @ vt).astype(np.float32)


def _rot_z(a: float) -> np.ndarray:
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], np.float32)


def _rot_y(a: float) -> np.ndarray:
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], np.float32)


def is_fist(hand) -> bool:
    w = hand.world
    palm = np.linalg.norm(w[9] - w[0]) + 1e-6
    curl = np.mean([np.linalg.norm(w[i] - w[0]) for i in (8, 12, 16, 20)]) / palm
    return bool(curl < FIST_CURL)


@dataclass(frozen=True)
class Features:
    """Per-hand measurements used by the gestures (smoothed, angles unwrapped)."""
    palm: np.ndarray     # px
    size: float          # apparent palm size in px (depth proxy)
    roll: float          # rad, screen-plane twist
    yaw: float           # rad, palm turned left/right


class _HandFilter:
    def __init__(self) -> None:
        self.f = {k: OneEuro(min_cutoff=1.0, beta=0.008) for k in ("palm", "roll", "yaw")}
        self.f["size"] = OneEuro(min_cutoff=0.4, beta=0.002)  # palm size is the noisiest signal
        self.raw = {}
        self.acc = {"roll": 0.0, "yaw": 0.0}

    def _unwrap(self, key: str, a: float) -> float:
        prev = self.raw.get(key)
        self.raw[key] = a
        if prev is not None:
            self.acc[key] += _wrap(a - prev)
        return self.acc[key]

    def __call__(self, hand, dt: float) -> Features:
        px, w = hand.px, hand.world
        up2 = px[9] - px[0]
        size = float(np.sqrt(np.linalg.norm(up2) * np.linalg.norm(px[5] - px[17])))
        roll = self._unwrap("roll", float(np.arctan2(up2[0], -up2[1])))
        right = w[5] - w[17]
        yaw = self._unwrap("yaw", float(np.arctan2(right[2], right[0])))
        return Features(self.f["palm"](px[[0, 5, 9, 13, 17]].mean(axis=0), dt),
                        float(self.f["size"](size, dt)),
                        float(self.f["roll"](roll, dt)),
                        float(self.f["yaw"](yaw, dt)))


@dataclass(frozen=True)
class Grip:
    rot: np.ndarray
    centre: np.ndarray
    scale: float
    feats: tuple         # Features of each holding hand at grab time


class Manipulator:
    def __init__(self, centre, scale: float, rot: np.ndarray) -> None:
        self.centre = np.asarray(centre, np.float32)
        self.scale = float(scale)
        self.rot = rot.astype(np.float32)
        self.spin = IDLE_SPIN.copy()
        self.mode = "IDLE"
        self.grip = None
        self.filters = {}
        self.holding = []      # Features of hands currently holding (for drawing)

    def update(self, hands: list, dt: float) -> None:
        dt = max(dt, 1e-3)
        for slot in [s for s in self.filters if s >= len(hands)]:
            del self.filters[slot]
        feats = [self.filters.setdefault(i, _HandFilter())(h, dt) for i, h in enumerate(hands[:2])]
        holding = tuple(f for f, h in zip(feats, hands) if not is_fist(h))
        self.holding = list(holding)
        mode = {0: "IDLE", 1: "ONE_HAND", 2: "HANDLE_BAR"}[len(holding)]
        if mode != self.mode:  # clutch: re-anchor whenever the set of holding hands changes
            if mode == "IDLE" and float(np.linalg.norm(self.spin)) < THROW_MIN:
                self.spin = np.zeros(3, np.float32)  # gentle release: stop dead
            self.mode = mode
            self.grip = Grip(self.rot.copy(), self.centre.copy(), self.scale, holding) if holding else None
        prev = self.rot.copy()
        if mode == "ONE_HAND":
            self._one_hand(holding[0])
        elif mode == "HANDLE_BAR":
            self._handle_bar(*holding)
        else:
            self._coast(dt)
        if mode != "IDLE":  # track angular velocity so letting go throws it
            measured = _axis_angle(self.rot @ prev.T) / dt
            self.spin = self.spin * 0.6 + measured * 0.4
            n = float(np.linalg.norm(self.spin))
            if n > MAX_SPIN:
                self.spin *= MAX_SPIN / n

    def _one_hand(self, f: Features) -> None:
        g, f0 = self.grip, self.grip.feats[0]
        self.centre = g.centre + (f.palm - f0.palm)
        ratio = 1.0 + _deadzone(f.size / f0.size - 1.0, ZOOM_DEADZONE)
        self.scale = float(np.clip(g.scale * ratio ** ZOOM_POWER, *SCALE_RANGE))
        roll = _deadzone(f.roll - f0.roll, ANGLE_DEADZONE) * ROLL_GAIN
        yaw = _deadzone(f.yaw - f0.yaw, ANGLE_DEADZONE) * YAW_GAIN
        self.rot = _orthonormal(_rot_z(roll) @ _rot_y(yaw) @ g.rot)

    def _handle_bar(self, a: Features, b: Features) -> None:
        g = self.grip
        a0, b0 = g.feats
        if a.palm[0] > b.palm[0]:
            a, b, a0, b0 = b, a, b0, a0
        bar, bar0 = b.palm - a.palm, b0.palm - a0.palm
        self.scale = float(np.clip(g.scale * np.linalg.norm(bar) / (np.linalg.norm(bar0) + 1e-6), *SCALE_RANGE))
        roll = float(np.arctan2(bar[1], bar[0]) - np.arctan2(bar0[1], bar0[0]))
        depth = np.log(b.size / a.size) - np.log(b0.size / a0.size)  # one hand nearer the camera
        self.rot = _orthonormal(_rot_z(roll) @ _rot_y(float(depth) * 2.5) @ g.rot)
        self.centre = g.centre + ((a.palm + b.palm) - (a0.palm + b0.palm)) / 2

    def _coast(self, dt: float) -> None:
        self.rot = _orthonormal(_exp(self.spin * dt) @ self.rot)
        self.spin = IDLE_SPIN + (self.spin - IDLE_SPIN) * INERTIA_DAMP

    @property
    def spin_speed(self) -> float:
        return float(np.linalg.norm(self.spin))
