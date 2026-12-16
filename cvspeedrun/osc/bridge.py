"""`./run osc`: stream our smoothed hand gestures to TouchDesigner (or any OSC app) over UDP.

Uses the same pipeline as the attractor demo: right hand = movement (Manipulator), left hand = controls
(ControlHand). In TouchDesigner add an OSC In CHOP on the same port; each address becomes a channel.

  /move/holding        1 while the right hand holds (open), 0 on fist / no hand
  /move/x  /move/y     object centre, 0..1 of the frame (y down)
  /move/zoom           scale factor (1 = as grabbed)
  /move/rx /ry /rz     object rotation, degrees (XYZ euler)
  /move/spin           angular speed, rad/s (throw)
  /control/active      1 while the left hand is visible
  /control/spread      0..1 finger spread (closed -> wide)
  /control/dial        -1..1 wrist turn (left -> right)
  /control/pinch       1 while pinching
  /control/tap         1 on the frame a pinch starts (trigger)
  /control/taps        running count of pinches (robust trigger: react when it changes)
  /lens/active         1 while both hands frame a lens
  /lens/c0x ... c3y    lens corners, 0..1 (y down), convex order
  /lens/effect         lens effect index (press E in the preview window)
  /show/index          which TouchDesigner effect to show, 0-3 (press 1-4 in the preview window)
  /hand/count          hands visible
"""
import argparse
import socket
import time

import cv2
import numpy as np

from .. import config as C
from ..camera import FrameGrabber, HELP, open_camera
from ..demos.attractor import RHO_RANGE, rotation
from ..demos.controls import ControlHand
from ..demos.lens import as_quad, lens_corners
from ..demos.hands_demo import split_roles
from ..demos.manipulate import Manipulator
from ..draw import darken, skeleton
from ..text import put
from ..vision.hands import HandTracker
from ..vision.smooth import SlotSmoother
from .encode import bundle, message

DEFAULT_PORT = 7000
LENS_EFFECTS = 4
WINDOW = "CV Speedrun OSC"


def euler_xyz(r: np.ndarray) -> tuple:
    """Rotation matrix -> XYZ euler angles in degrees (TouchDesigner's default rotate order is XYZ-ish)."""
    sy = float(np.hypot(r[0, 0], r[1, 0]))
    if sy > 1e-6:
        x, y, z = np.arctan2(r[2, 1], r[2, 2]), np.arctan2(-r[2, 0], sy), np.arctan2(r[1, 0], r[0, 0])
    else:
        x, y, z = np.arctan2(-r[1, 2], r[1, 1]), np.arctan2(-r[2, 0], sy), 0.0
    return tuple(float(np.degrees(a)) for a in (x, y, z))


def lens_messages(quad, effect: int, w: int, h: int) -> list:
    msgs = [message("/lens/active", int(quad is not None)), message("/lens/effect", effect)]
    if quad is not None:
        q = list(quad[:4]) + [quad[-1]] * (4 - len(quad[:4]))  # a 3-point hull repeats its last corner
        for i, (x, y) in enumerate(q):
            msgs += [message(f"/lens/c{i}x", x / w), message(f"/lens/c{i}y", y / h)]
    return msgs


def frame_messages(m: Manipulator, ctl, n_hands: int, w: int, h: int, base_scale: float, taps: int = 0) -> list:
    rx, ry, rz = euler_xyz(m.rot)
    msgs = [message("/move/holding", int(bool(m.holding))),
            message("/move/x", m.centre[0] / w), message("/move/y", m.centre[1] / h),
            message("/move/zoom", m.scale / base_scale),
            message("/move/rx", rx), message("/move/ry", ry), message("/move/rz", rz),
            message("/move/spin", m.spin_speed),
            message("/control/active", int(ctl is not None)),
            message("/hand/count", n_hands)]
    if ctl is not None:
        spread = (ctl.rho - RHO_RANGE[0]) / (RHO_RANGE[1] - RHO_RANGE[0])
        dial = (ctl.speed - 1.0) / 2.0 if ctl.speed >= 1 else ctl.speed - 1.0
        msgs += [message("/control/spread", spread), message("/control/dial", dial),
                 message("/control/pinch", int(ctl.pinching)), message("/control/tap", int(ctl.tapped))]
    else:
        msgs.append(message("/control/tap", 0))
    msgs.append(message("/control/taps", taps))
    return msgs


def _preview(frame, hands, m, ctl, port) -> np.ndarray:
    img = darken(frame, 0.3)
    for hnd in hands:
        skeleton(img, hnd, accent_tip=False)
    put(img, f"OSC -> 127.0.0.1:{port}    1 attractor  2 tree  3 lens  4 depth    e lens effect", 28, 30, 18, C.WHITE, kind="light")
    put(img, f"move {'HOLD' if m.holding else '-'}  zoom x{m.scale / 210:.2f}   "
             f"control {'ON' if ctl else '-'}" + (f"  pinch {int(ctl.pinching)}" if ctl else ""), 28, 58, 14, C.SOFT, kind="light")
    return img


def run(port: int, host: str, show: bool) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    cap = open_camera()
    grabber = FrameGrabber(cap)
    tracker = HandTracker()
    base = 210.0
    manip, controls = Manipulator((C.CAM_W / 2, C.CAM_H / 2), base, rotation(0.0, 0.0)), ControlHand()
    lens_smooth = SlotSmoother(min_cutoff=1.0, beta=0.006)
    t0 = last = time.perf_counter()
    seq = taps = effect = show = 0
    print(f"streaming hand gestures as OSC to {host}:{port} (q in the preview window or Ctrl-C to stop)")
    try:
        if show:
            cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
        while True:
            seq, raw = grabber.next(seq)
            now = time.perf_counter()
            dt, last = min(0.05, now - last), now
            frame = cv2.flip(raw, 1)
            rgb = np.ascontiguousarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            hands = sorted(tracker.detect(rgb, int((now - t0) * 1000)), key=lambda hd: hd.px[0][0])[:2]
            mover, control = split_roles(hands)
            manip.update([mover] if mover else [], dt)
            ctl = controls.read(control, dt) if control else None
            if ctl is None:
                controls.reset()
            taps += int(bool(ctl and ctl.tapped))
            h, w = frame.shape[:2]
            corners = lens_corners(hands)
            quad = None
            if corners is not None:
                quad = as_quad(np.array([lens_smooth(0, f"c{i}", c, dt) for i, c in enumerate(corners)]))
            msgs = frame_messages(manip, ctl, len(hands), w, h, base, taps) + lens_messages(quad, effect, w, h)
            msgs.append(message("/show/index", show))
            sock.sendto(bundle(msgs), (host, port))
            if show:
                cv2.imshow(WINDOW, _preview(frame, hands, manip, ctl, port))
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    return
                if key in (ord("e"), ord("E")):
                    effect = (effect + 1) % LENS_EFFECTS
                if ord("1") <= key <= ord("4"):
                    show = key - ord("1")
    except RuntimeError as err:
        raise SystemExit(f"{HELP} ({err})")
    finally:
        grabber.stop()
        cap.release()
        tracker.close()
        sock.close()
        cv2.destroyAllWindows()


def main(args: list) -> None:
    p = argparse.ArgumentParser(prog="./run osc", description="Stream hand gestures to TouchDesigner over OSC.")
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--no-preview", action="store_true", help="don't open the tracking preview window")
    a = p.parse_args(args)
    if not 1 <= a.port <= 65535:
        raise SystemExit("port must be 1-65535")
    run(a.port, a.host, not a.no_preview)
