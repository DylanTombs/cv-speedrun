"""Hands demo, two stages (Space): lens between hands -> Lorenz attractor you hold."""
import cv2
import numpy as np

from .. import ui
from ..draw import darken, skeleton
from ..text import put
from ..vision.smooth import SlotSmoother
from .. import config as C
from .attractor import PARAMS, Attractor, View, rotation
from .controls import ControlHand
from .manipulate import Manipulator
from .lens import EFFECTS, apply_lens, as_quad, lens_corners

STAGES = ("lens", "attractor")
TITLES = {"lens": "Hand Lens", "attractor": "Lorenz Attractor"}
PALM_IDS = [0, 5, 9, 13, 17]


def _hand_rows(hands, ctx, extra=None) -> list:
    rows = []
    for i, h in enumerate(hands, 1):
        tip = h.px[8]
        if extra:
            rows.append(f"HAND_{i}_{extra[0]}:{extra[1](h)}")
        rows += [f"HAND_{i}_POSITION_X:{tip[0] / ctx.w:.2f}",
                 f"HAND_{i}_POSITION_Y:{tip[1] / ctx.h:.2f}",
                 f"HAND_{i}_POSITION_Z:{h.z[8]:.2f}"]
    return rows


class HandsDemo:
    name = "hands"

    def __init__(self) -> None:
        self.stage = 0
        self.effect = 0
        self.attractor = Attractor()
        self.manip = Manipulator((640.0, 380.0), 210.0, rotation(-0.15, 0.22))
        self.controls = ControlHand()
        self.smooth = SlotSmoother(min_cutoff=1.0, beta=0.006)

    @property
    def hint(self) -> str:
        extra = "   e effect" if STAGES[self.stage] == "lens" else ""
        return f"space  next stage ({STAGES[(self.stage + 1) % len(STAGES)]}){extra}"

    def on_key(self, k: int) -> bool:
        if k == ord(" "):
            self.stage = (self.stage + 1) % len(STAGES)
            return True
        if k in (ord("e"), ord("E")) and STAGES[self.stage] == "lens":
            self.effect = (self.effect + 1) % len(EFFECTS)
            return True
        return False

    def process(self, ctx) -> np.ndarray:
        hands = sorted(ctx.hands(), key=lambda h: h.px[0][0])  # stable left -> right slots
        self.smooth.drop_missing(len(hands))
        stage = STAGES[self.stage]
        img = darken(ctx.frame, 0.55 if stage == "attractor" else 0.15)
        getattr(self, f"_{stage}")(img, ctx, hands)
        if ctx.show_text:
            ui.title(img, TITLES[stage])
        return img

    def _lens(self, img, ctx, hands):
        corners = lens_corners(hands)
        quad = None
        if corners is not None:
            smoothed = np.array([self.smooth(0, f"lens{i}", c, ctx.dt) for i, c in enumerate(corners)])
            quad = as_quad(smoothed)
        if quad is not None:
            apply_lens(img, ctx, quad, self.effect)
        for h in hands:
            skeleton(img, h)
        if ctx.show_text:
            area = int(cv2.contourArea(quad.astype(np.float32))) if quad is not None else 0
            ui.params(img, [("effect", EFFECTS[self.effect][0]), ("area", f"{area} px" if area else "frame it with both hands")])
            ui.readouts(img, _hand_rows(hands, ctx))

    def _attractor(self, img, ctx, hands):
        mover, control = split_roles(hands[:2])
        m, a = self.manip, self.attractor
        m.update([mover] if mover else [], ctx.dt)
        ctl = self.controls.read(control, ctx.dt) if control else None
        if ctl is None:
            self.controls.reset()
        else:
            a.rho = ctl.rho
            if ctl.tapped:
                a.spawn_twin()
        a.step(ctl.speed if ctl else 1.0, ctx.dt)
        view = View(float(m.centre[0]), float(m.centre[1]), m.scale, m.rot)
        a.draw(img, view, held=bool(m.holding))
        for h in hands[:2]:
            skeleton(img, h, accent_tip=False)
        self._grip_feedback(img, m, view)
        if ctl:
            self._control_feedback(img, ctl)
        if ctx.show_text:
            div = a.divergence
            ui.params(img, [("rho", f"{a.rho:.2f}"), ("regime", "chaotic" if a.rho > 24.74 else "stable spiral")]
                      + list(PARAMS.items()))
            ui.readouts(img, [f"MOVE_HAND:{m.mode}", f"ZOOM:x{m.scale / 210:.2f}",
                              f"CONTROL_HAND:{'ACTIVE' if ctl else 'NONE'}",
                              f"TIME_SPEED:x{ctl.speed if ctl else 1.0:.2f}",
                              f"DIVERGENCE:{div:.4f}" if div is not None else "DIVERGENCE:pinch to spawn twin"])

    def _grip_feedback(self, img, m, view):
        if not m.holding:
            return
        f = m.holding[0]
        pt = (int(f.palm[0]), int(f.palm[1]))
        cv2.circle(img, pt, 7, C.ACCENT, -1, cv2.LINE_AA)
        cv2.circle(img, pt, 14, C.WHITE, 1, cv2.LINE_AA)
        cv2.line(img, pt, (int(view.cx), int(view.cy)), (150, 150, 150), 1, cv2.LINE_AA)
        put(img, f"x{m.scale / 210:.2f}", pt[0], pt[1] + 30, 13, C.WHITE, kind="sans", align="center")

    def _control_feedback(self, img, ctl):
        """A dial arc above the control palm: tick = time speed; label = rho."""
        c = (int(ctl.palm[0]), int(ctl.palm[1]))
        r = 46
        cv2.ellipse(img, c, (r, r), -90, -60, 60, (120, 120, 120), 1, cv2.LINE_AA)
        frac = (ctl.speed - 1.0) / 2.0 if ctl.speed >= 1 else ctl.speed - 1.0
        ang = np.radians(-90 + frac * 60)
        tip = (int(c[0] + np.cos(ang) * r), int(c[1] + np.sin(ang) * r))
        cv2.line(img, c, tip, C.WHITE, 1, cv2.LINE_AA)
        cv2.circle(img, tip, 4, C.GOLD, -1, cv2.LINE_AA)
        if ctl.pinching:
            cv2.circle(img, c, 10, C.GOLD, -1, cv2.LINE_AA)
        put(img, f"\u03c1 {self.attractor.rho:.1f}   x{ctl.speed:.1f}", c[0], c[1] + 34, 13, C.WHITE, kind="sans", align="center")


def split_roles(hands: list) -> tuple:
    """(movement hand, control hand). Right hand moves, left controls; one hand always moves."""
    if not hands:
        return None, None
    if len(hands) == 1:
        return hands[0], None
    a, b = hands
    if a.side != b.side and "Right" in (a.side, b.side):
        return (a, b) if a.side == "Right" else (b, a)
    return (b, a) if b.px[0][0] > a.px[0][0] else (a, b)  # fallback: screen-right moves
