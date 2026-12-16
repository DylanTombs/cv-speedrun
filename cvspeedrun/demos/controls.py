"""The control hand: reads physics controls from the second hand.

  finger spread  -> rho (chaos): closed = stable spiral, wide open = full chaos
  dial (roll)    -> time speed: turn left to slow / pause, right to speed up
  pinch          -> one 'tap' event on the rising edge (spawns the butterfly twin)
Values are smoothed; pinch uses hysteresis so it fires once per pinch.
"""
from dataclasses import dataclass

import numpy as np

from ..vision.smooth import OneEuro

RHO_RANGE = (12.0, 38.0)    # below ~24.7 the Lorenz butterfly collapses into a stable spiral
SPREAD_RANGE = (0.6, 1.6)      # fingertip spread / palm length, closed -> wide
DIAL_RANGE = np.radians(60)    # +-60 deg of wrist turn covers the speed range
SPEED_RANGE = (0.0, 3.0)
PINCH_ON, PINCH_OFF = 0.30, 0.45


@dataclass(frozen=True)
class Controls:
    rho: float
    speed: float
    tapped: bool
    pinching: bool
    palm: np.ndarray


def _spread(w: np.ndarray) -> float:
    palm = np.linalg.norm(w[9] - w[0]) + 1e-6
    tips = w[[4, 8, 12, 16, 20]]
    return float(np.mean(np.linalg.norm(tips - tips.mean(axis=0), axis=1)) * 2 / palm)


def _dial(px: np.ndarray) -> float:
    up = px[9] - px[0]
    return float(np.arctan2(up[0], -up[1]))  # 0 = fingers straight up, + = turned right


class ControlHand:
    def __init__(self) -> None:
        self.f_spread = OneEuro(min_cutoff=0.8, beta=0.01)
        self.f_dial = OneEuro(min_cutoff=0.8, beta=0.01)
        self.f_palm = OneEuro(min_cutoff=1.0, beta=0.008)
        self.pinching = False

    def read(self, hand, dt: float) -> Controls:
        w = hand.world
        spread = float(self.f_spread(_spread(w), dt))
        t = np.clip((spread - SPREAD_RANGE[0]) / (SPREAD_RANGE[1] - SPREAD_RANGE[0]), 0, 1)
        rho = RHO_RANGE[0] + t * (RHO_RANGE[1] - RHO_RANGE[0])
        dial = float(np.clip(self.f_dial(_dial(hand.px), dt) / DIAL_RANGE, -1, 1))
        speed = 1.0 + dial * (SPEED_RANGE[1] - 1.0) if dial > 0 else 1.0 + dial * (1.0 - SPEED_RANGE[0])
        ratio = np.linalg.norm(w[4] - w[8]) / (np.linalg.norm(w[9] - w[0]) + 1e-6)
        was = self.pinching
        self.pinching = bool(ratio < PINCH_ON or (was and ratio < PINCH_OFF))
        palm = self.f_palm(hand.px[[0, 5, 9, 13, 17]].mean(axis=0), dt)
        return Controls(float(rho), float(speed), self.pinching and not was, self.pinching, palm)

    def reset(self) -> None:
        self.__init__()
