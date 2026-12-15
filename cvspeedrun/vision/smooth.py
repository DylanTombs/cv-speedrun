"""One Euro filter: heavy smoothing when a point is slow (kills jitter), light when fast (keeps it responsive)."""
import math

import numpy as np


def _alpha(cutoff: float, dt: float) -> float:
    tau = 1.0 / (2 * math.pi * cutoff)
    return 1.0 / (1.0 + tau / dt)


class OneEuro:
    def __init__(self, min_cutoff: float = 1.2, beta: float = 0.004, d_cutoff: float = 1.0) -> None:
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.x = self.dx = None

    def __call__(self, value, dt: float) -> np.ndarray:
        v = np.asarray(value, np.float32)
        dt = max(dt, 1e-3)
        if self.x is None:
            self.x, self.dx = v, np.zeros_like(v)
            return v
        dx = (v - self.x) / dt
        self.dx = self.dx + _alpha(self.d_cutoff, dt) * (dx - self.dx)
        cutoff = self.min_cutoff + self.beta * float(np.linalg.norm(self.dx))
        self.x = self.x + _alpha(cutoff, dt) * (v - self.x)
        return self.x

    def reset(self) -> None:
        self.x = self.dx = None


class SlotSmoother:
    """Smooths per-hand points with stable slots (hands sorted left -> right on screen)."""

    def __init__(self, **kw) -> None:
        self.kw = kw
        self.filters = {}

    def __call__(self, slot: int, key: str, value, dt: float) -> np.ndarray:
        f = self.filters.setdefault((slot, key), OneEuro(**self.kw))
        return f(value, dt)

    def drop_missing(self, n_slots: int) -> None:
        for slot, key in list(self.filters):
            if slot >= n_slots:
                del self.filters[(slot, key)]
