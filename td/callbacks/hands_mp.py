"""Script CHOP callbacks: our gesture logic fed by the MediaPipe TouchDesigner plugin (no OSC bridge).

Finds the plugin's hand joints CHOP anywhere in the project (channels like h1:index_finger_tip:x,
x/y in 0..1 with y up), rebuilds each hand, and runs the same tuned logic as the Python app:
right hand = movement (Manipulator), left hand = controls (ControlHand), both hands = lens corners.
Outputs the channel set every effect already reads (move_*, control_*, lens_*, td_*, hand_count).
`op`, `absTime` and `CHOP` are TouchDesigner globals; __REPO__ is filled in by the build.
"""
import sys

import numpy as np

REPO = "__REPO__"
if REPO not in sys.path:
    sys.path.insert(0, REPO)
from cvspeedrun.demos.controls import RHO_RANGE, ControlHand  # noqa: E402
from cvspeedrun.demos.manipulate import Manipulator  # noqa: E402
from cvspeedrun.vision.smooth import SlotSmoother  # noqa: E402

W, H = 1280, 720
ORTHO_W, ORTHO_H = 16.0, 9.0
BASE = 210.0
MIRROR = True            # the plugin sees the raw webcam; our camera feed is mirrored
SEARCH_EVERY = 2.0       # seconds between searches for the plugin while it isn't found
JOINTS = ("wrist", "thumb_cmc", "thumb_mcp", "thumb_ip", "thumb_tip",
          "index_finger_mcp", "index_finger_pip", "index_finger_dip", "index_finger_tip",
          "middle_finger_mcp", "middle_finger_pip", "middle_finger_dip", "middle_finger_tip",
          "ring_finger_mcp", "ring_finger_pip", "ring_finger_dip", "ring_finger_tip",
          "pinky_mcp", "pinky_pip", "pinky_dip", "pinky_tip")
THUMB, INDEX = 4, 8
STATE = {}


class Hand:
    """The fields our gesture code reads (same shape as cvspeedrun.vision.hands.Hand)."""

    def __init__(self, side, px, world):
        self.side, self.px, self.world = side, px, world
        self.z = world[:, 2]


def _state():
    if "manip" not in STATE:
        STATE.update(manip=Manipulator((W / 2, H / 2), BASE, np.eye(3, dtype=np.float32)),
                     controls=ControlHand(), lens=SlotSmoother(min_cutoff=1.0, beta=0.006),
                     taps=0, src=None, searched=-1e9, t=None)
    return STATE


def _find_source(now):
    st = _state()
    src = op(st["src"]) if st["src"] else None
    if src is not None:
        return src
    if now - st["searched"] < SEARCH_EVERY:
        return None
    st["searched"] = now
    for c in op("/").findChildren(type=CHOP):
        if c.chan("h1:wrist:x") is not None and c.chan("h1:index_finger_tip:y") is not None:
            st["src"] = c.path
            return c
    return None


def read_hands(get):
    """get(name) -> float or None. Returns hands with pixel + scale-free 'world' coords, y down."""
    hands = []
    for n in range(1, 5):
        if get(f"h{n}:wrist:x") is None:
            break
        x = np.array([get(f"h{n}:{j}:x") for j in JOINTS], np.float32)
        y_up = np.array([get(f"h{n}:{j}:y") for j in JOINTS], np.float32)
        z = np.array([get(f"h{n}:{j}:z") for j in JOINTS], np.float32)
        if not np.any(x) and not np.any(y_up):
            continue  # hand not detected: all zeros
        if MIRROR:
            x = 1.0 - x
        px = np.stack([x * W, (1.0 - y_up) * H], axis=1)
        world = np.stack([px[:, 0], px[:, 1], z * W], axis=1) / W
        left, right = get(f"h{n}:Leftness") or 0.0, get(f"h{n}:Rightness") or 0.0
        side = "Left" if left >= right else "Right"
        if MIRROR:
            side = "Right" if side == "Left" else "Left"
        hands.append(Hand(side, px, world))
    return sorted(hands, key=lambda h: h.px[0][0])[:2]


def split_roles(hands):
    """(movement hand, control hand): right hand moves, left controls; a lone hand moves."""
    if not hands:
        return None, None
    if len(hands) == 1:
        return hands[0], None
    a, b = hands
    if a.side != b.side:
        return (a, b) if a.side == "Right" else (b, a)
    return (b, a)  # same label: screen-right moves


def lens_quad(hands, smooth, dt):
    if len(hands) < 2:
        return None
    a, b = hands
    pts = np.array([a.px[INDEX], b.px[INDEX], b.px[THUMB], a.px[THUMB]], np.float32)
    pts = np.array([smooth(0, f"c{i}", p, dt) for i, p in enumerate(pts)])
    c = pts.mean(axis=0)
    order = np.argsort(np.arctan2(pts[:, 1] - c[1], pts[:, 0] - c[0]))
    quad = pts[order]
    area = 0.5 * abs(np.dot(quad[:, 0], np.roll(quad[:, 1], 1)) - np.dot(quad[:, 1], np.roll(quad[:, 0], 1)))
    return quad if area > 600 else None


def euler_xyz(r):
    sy = float(np.hypot(r[0, 0], r[1, 0]))
    if sy > 1e-6:
        x, y, z = np.arctan2(r[2, 1], r[2, 2]), np.arctan2(-r[2, 0], sy), np.arctan2(r[1, 0], r[0, 0])
    else:
        x, y, z = np.arctan2(-r[1, 2], r[1, 1]), np.arctan2(-r[2, 0], sy), 0.0
    return tuple(float(np.degrees(a)) for a in (x, y, z))


def compute(hands, dt):
    """All output channels for one frame (pure: testable outside TouchDesigner)."""
    st = _state()
    mover, control = split_roles(hands)
    m = st["manip"]
    m.update([mover] if mover else [], dt)
    ctl = st["controls"].read(control, dt) if control else None
    if ctl is None:
        st["controls"].reset()
    st["taps"] += int(bool(ctl and ctl.tapped))
    rx, ry, rz = euler_xyz(m.rot)
    out = {"move_holding": float(bool(m.holding)), "move_x": m.centre[0] / W, "move_y": m.centre[1] / H,
           "move_zoom": m.scale / BASE, "move_rx": rx, "move_ry": ry, "move_rz": rz, "move_spin": m.spin_speed,
           "control_active": float(ctl is not None), "control_spread": 0.6, "control_dial": 0.0,
           "control_pinch": 0.0, "control_tap": 0.0, "control_taps": float(st["taps"]),
           "hand_count": float(len(hands))}
    if ctl is not None:
        out["control_spread"] = (ctl.rho - RHO_RANGE[0]) / (RHO_RANGE[1] - RHO_RANGE[0])
        out["control_dial"] = (ctl.speed - 1.0) / 2.0 if ctl.speed >= 1 else ctl.speed - 1.0
        out["control_pinch"], out["control_tap"] = float(ctl.pinching), float(ctl.tapped)
    quad = lens_quad(hands, st["lens"], dt)
    out["lens_active"] = float(quad is not None)
    q = list(quad) if quad is not None else [np.array([W / 2, H / 2])] * 4
    for i, (x, y) in enumerate(q[:4]):
        out[f"lens_c{i}x"], out[f"lens_c{i}y"] = float(x / W), float(y / H)
    out["td_rx"], out["td_ry"], out["td_rz"] = rx, -ry, -rz      # y-up / z-toward-camera
    out["td_x"] = (out["move_x"] - 0.5) * ORTHO_W
    out["td_y"] = (0.5 - out["move_y"]) * ORTHO_H
    return out


def onCook(scriptOp):
    st = _state()
    now = absTime.seconds
    dt = 1 / 60 if st["t"] is None else min(max(now - st["t"], 1e-3), 0.1)
    st["t"] = now
    src = _find_source(now)

    def get(name):
        c = src.chan(name) if src is not None else None
        return float(c.eval()) if c is not None else None

    out = compute(read_hands(get) if src is not None else [], dt)
    out["source_found"] = float(src is not None)
    scriptOp.clear()
    for k, v in out.items():
        scriptOp.appendChan(k)[0] = float(v)
