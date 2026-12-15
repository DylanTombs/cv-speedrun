"""MediaPipe hand tracking: 21 screen landmarks + 21 metric world landmarks per hand."""
from dataclasses import dataclass

import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision

from ..models import ensure

TIPS = (4, 8, 12, 16, 20)
PIPS = (3, 6, 10, 14, 18)
FINGERS = [(1, 2, 3, 4), (5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (17, 18, 19, 20)]
PALM = [(0, 1), (0, 5), (5, 9), (9, 13), (13, 17), (0, 17)]


@dataclass(frozen=True)
class Hand:
    side: str
    score: float
    px: np.ndarray      # (21, 2) pixel coords
    z: np.ndarray       # (21,) relative depth
    world: np.ndarray   # (21, 3) metres, origin near hand centre


def fingers_up(h: Hand) -> int:
    """A finger is 'up' when its tip is further from the palm base than its middle joint."""
    base = h.px[0]
    count = 0
    for tip, pip in zip(TIPS[1:], PIPS[1:]):
        count += np.linalg.norm(h.px[tip] - base) > np.linalg.norm(h.px[pip] - base) * 1.1
    # thumb: tip further from the pinky knuckle than its own middle joint
    count += np.linalg.norm(h.px[4] - h.px[17]) > np.linalg.norm(h.px[3] - h.px[17]) * 1.1
    return int(count)


def palm_frame(h: Hand) -> np.ndarray:
    """3x3 rotation (columns = palm right, palm up, palm normal) from world landmarks."""
    w = h.world
    right = w[5] - w[17]
    up = w[9] - w[0]
    right = right / (np.linalg.norm(right) + 1e-9)
    normal = np.cross(right, up)
    normal = normal / (np.linalg.norm(normal) + 1e-9)
    up = np.cross(normal, right)
    return np.stack([right, up, normal], axis=1)


class HandTracker:
    def __init__(self) -> None:
        options = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(ensure("hand"))),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=2,
            min_hand_detection_confidence=0.4,
            min_hand_presence_confidence=0.4,
            min_tracking_confidence=0.4,
        )
        self._lm = vision.HandLandmarker.create_from_options(options)
        self._ts = -1

    def detect(self, rgb: np.ndarray, ts_ms: int) -> list:
        self._ts = max(ts_ms, self._ts + 1)
        res = self._lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), self._ts)
        h, w = rgb.shape[:2]
        hands = []
        for i, lms in enumerate(res.hand_landmarks):
            cat = res.handedness[i][0] if i < len(res.handedness) and res.handedness[i] else None
            world = res.hand_world_landmarks[i] if i < len(res.hand_world_landmarks) else lms
            hands.append(Hand(
                side=cat.category_name if cat else "Hand",
                score=cat.score if cat else 0.0,
                px=np.array([(p.x * w, p.y * h) for p in lms], np.float32),
                z=np.array([p.z for p in lms], np.float32),
                world=np.array([(p.x, p.y, p.z) for p in world], np.float32),
            ))
        return hands

    def close(self) -> None:
        self._lm.close()
