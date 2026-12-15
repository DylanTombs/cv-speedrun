"""Demo: football player detection + tracking + teams + pitch radar, on a pre-processed clip.

Detections come from cache/football_<stem>.npz (made by `./run prepare football`); this only draws.
"""
import sys

import cv2
import numpy as np

from .. import config as C
from .. import ui
from ..offline.football import GOALKEEPER, PLAYER, REFEREE, ROOT, cache_path
from ..offline.prepare import find_video
from ..text import put
from .video import VideoPlayer, fit, missing

sys.path.insert(0, str(ROOT / "third_party"))
from soccer_pitch import SoccerPitchConfiguration  # noqa: E402

AA = cv2.LINE_AA
PITCH = SoccerPitchConfiguration()
REF_COL = (190, 190, 190)
BALL_TRAIL = 14
RADAR_W = 420
RADAR_PAD = 14


def _vivid(bgr) -> tuple:
    """Brighten/saturate a shirt colour so it reads as a UI colour."""
    hsv = cv2.cvtColor(np.uint8([[bgr]]), cv2.COLOR_BGR2HSV)[0, 0].astype(int)
    hsv[1] = min(255, max(hsv[1], 150) + 40)
    hsv[2] = max(hsv[2], 210)
    return tuple(int(v) for v in cv2.cvtColor(np.uint8([[hsv]]), cv2.COLOR_HSV2BGR)[0, 0])


def _team_cols(raw) -> list:
    cols = [_vivid(c) for c in raw]
    if np.linalg.norm(np.subtract(cols[0], cols[1])) < 80:  # too similar: fall back to clean defaults
        cols = [(255, 160, 60), (60, 90, 255)]
    return cols


class FootballDemo:
    name = "football"
    hint = "v radar   space pause"

    def __init__(self) -> None:
        self.player = self.data = None
        self.error = None
        self.show_radar = True

    def _load(self):
        video = find_video("football")
        if video is None or not cache_path(video).exists():
            self.error = ["put a clip at videos/football.mp4", "run  ./run prepare football", "restart the app"]
            return
        self.player = VideoPlayer(video)
        d = np.load(cache_path(video))
        self.data = {k: d[k] for k in d.files}
        rows = self.data["rows"]
        self.starts = np.searchsorted(rows[:, 0], np.arange(int(self.data["frames"]) + 1))
        self.cols = _team_cols(self.data["team_colours"])

    def on_key(self, k: int) -> bool:
        if k in (ord("v"), ord("V")):
            self.show_radar = not self.show_radar
            return True
        if k == ord(" ") and self.player:
            self.player.toggle_pause(self._now)
            return True
        return False

    def _frame_rows(self, i: int):
        i = min(i, len(self.starts) - 2)
        a, b = self.starts[i], self.starts[i + 1]
        return self.data["rows"][a:b], self.data["teams"][a:b]

    def _teams(self, rows, teams) -> np.ndarray:
        """Team per row; goalkeepers join the team whose players are nearer on screen."""
        out = teams.astype(int).copy()
        feet_x = (rows[:, 4] + rows[:, 6]) / 2
        means = [feet_x[(rows[:, 2] == PLAYER) & (teams == t)].mean() if ((rows[:, 2] == PLAYER) & (teams == t)).any()
                 else np.nan for t in (0, 1)]
        for j in np.where(rows[:, 2] == GOALKEEPER)[0]:
            if not np.isnan(means).any():
                out[j] = int(np.argmin([abs(feet_x[j] - m) for m in means]))
        return out

    def _draw_players(self, img, rows, teams, s, ox, oy):
        for r, t in zip(rows, teams):
            x1, y1, x2, y2 = r[4] * s + ox, r[5] * s + oy, r[6] * s + ox, r[7] * s + oy
            cx, w = int((x1 + x2) / 2), max(x2 - x1, 8)
            col = REF_COL if int(r[2]) == REFEREE else (self.cols[t] if t >= 0 else C.WHITE)
            cv2.ellipse(img, (cx, int(y2)), (int(w * 0.6), int(w * 0.2)), 0, -45, 235, col, 2, AA)
            if int(r[1]) >= 0 and int(r[2]) != REFEREE:
                put(img, f"{int(r[1])}", cx, int(y2) + int(w * 0.2) + 4, 11, col, kind="sans", align="center")

    def _draw_ball(self, img, i, s, ox, oy):
        balls = self.data["ball"]
        trail = [balls[j] for j in range(max(0, i - BALL_TRAIL), i + 1) if not np.isnan(balls[j][0])]
        pts = [(int(x * s + ox), int(y * s + oy)) for x, y in trail]
        for k in range(1, len(pts)):
            a = k / len(pts)
            cv2.line(img, pts[k - 1], pts[k], tuple(int(255 * a) for _ in range(3)), 1, AA)
        if not np.isnan(balls[i][0]):
            x, y = pts[-1]
            tri = np.array([[x, y - 10], [x - 7, y - 22], [x + 7, y - 22]], np.int32)
            cv2.fillPoly(img, [tri], C.WHITE, AA)
            cv2.polylines(img, [tri], True, (30, 30, 30), 1, AA)

    def _to_pitch(self, i, pts) -> np.ndarray | None:
        h = self.data["homography"][min(i, len(self.data["homography"]) - 1)]
        if np.isnan(h).any() or not len(pts):
            return None
        return cv2.perspectiveTransform(np.asarray(pts, np.float32)[None], h)[0]

    def _radar(self, img, i, rows, teams):
        sc = RADAR_W / PITCH.length
        rh = int(PITCH.width * sc)
        x0, y0 = (img.shape[1] - RADAR_W) // 2, img.shape[0] - rh - 56
        panel = img[y0 - RADAR_PAD:y0 + rh + RADAR_PAD, x0 - RADAR_PAD:x0 + RADAR_W + RADAR_PAD]
        panel[:] = (panel * 0.25).astype(np.uint8)
        v = [(int(x0 + px * sc), int(y0 + py * sc)) for px, py in PITCH.vertices]
        for a, b in PITCH.edges:
            cv2.line(img, v[a - 1], v[b - 1], (120, 120, 120), 1, AA)
        cv2.circle(img, (int(x0 + PITCH.length / 2 * sc), int(y0 + PITCH.width / 2 * sc)),
                   int(PITCH.centre_circle_radius * sc), (120, 120, 120), 1, AA)
        feet = [((r[4] + r[6]) / 2, r[7]) for r in rows]
        on_pitch = self._to_pitch(i, feet)
        if on_pitch is None:
            put(img, "PITCH NOT LOCKED", x0 + RADAR_W / 2, y0 + rh / 2 - 8, 12, C.SOFT, kind="sans", align="center")
            return
        for (px, py), r, t in zip(on_pitch, rows, teams):
            col = REF_COL if int(r[2]) == REFEREE else (self.cols[t] if t >= 0 else C.WHITE)
            p = (int(x0 + px * sc), int(y0 + py * sc))
            if x0 - 4 <= p[0] <= x0 + RADAR_W + 4 and y0 - 4 <= p[1] <= y0 + rh + 4:
                cv2.circle(img, p, 5, col, -1, AA)
                cv2.circle(img, p, 5, (20, 20, 20), 1, AA)
        ball = self.data["ball"][i]
        bp = None if np.isnan(ball[0]) else self._to_pitch(i, [ball])
        if bp is not None:
            cv2.circle(img, (int(x0 + bp[0][0] * sc), int(y0 + bp[0][1] * sc)), 4, C.WHITE, -1, AA)

    def process(self, ctx) -> np.ndarray:
        self._now = ctx.now
        if self.player is None and self.error is None:
            self._load()
        if self.error:
            return missing(ctx, "Football Player Detection", self.error)
        i, frame = self.player.read(ctx.now)
        i = min(i, int(self.data["frames"]) - 1)
        img, s, ox, oy = fit(frame, ctx.w, ctx.h)
        rows, teams = self._frame_rows(i)
        teams = self._teams(rows, teams)
        self._draw_players(img, rows, teams, s, ox, oy)
        self._draw_ball(img, i, s, ox, oy)
        if self.show_radar:
            self._radar(img, i, rows, teams)
        if ctx.show_text:
            kinds = rows[:, 2].astype(int)
            ui.title(img, "Football Player Detection")
            ui.params(img, [("model", "yolov8 · roboflow sports"), ("tracker", "bytetrack"), ("teams", "k-means shirt colour"),
                            ("players", int((kinds == PLAYER).sum() + (kinds == GOALKEEPER).sum())),
                            ("team a", int((teams == 0).sum())), ("team b", int((teams == 1).sum())),
                            ("referees", int((kinds == REFEREE).sum()))])
            ball = self.data["ball"][i]
            bp = None if np.isnan(ball[0]) else self._to_pitch(i, [ball])
            ui.readouts(img, [f"FRAME:{i + 1}/{self.player.n}",
                              f"BALL_X:{bp[0][0] / 100:.1f}m" if bp is not None else "BALL_X:-",
                              f"BALL_Y:{bp[0][1] / 100:.1f}m" if bp is not None else "BALL_Y:-",
                              f"TRACKS:{len(set(rows[:, 1].astype(int)) - {-1})}"])
        return img
