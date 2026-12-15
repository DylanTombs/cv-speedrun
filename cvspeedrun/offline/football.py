"""Pre-process a football clip with Roboflow's football models (github.com/roboflow/sports, MIT).

Per frame:  players / goalkeepers / referees (+ ball) with ByteTrack IDs (player model),
            ball fallback (ball model) when the player model misses it,
            pitch keypoints -> homography frame -> pitch (every PITCH_EVERY frames, carried between).
Then:       team per track from shirt colour (k-means on torso colours, majority vote over time).
Output:     cache/football_<video stem>.npz, read by demos/football.py for real-time playback.
"""
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "models"
CACHE = ROOT / "cache"
sys.path.insert(0, str(ROOT / "third_party"))
from soccer_pitch import SoccerPitchConfiguration  # noqa: E402

BALL, GOALKEEPER, PLAYER, REFEREE = 0, 1, 2, 3
CONF = 0.3
PITCH_CONF = 0.5
PITCH_EVERY = 3
IMGSZ = 1280


def cache_path(video: Path) -> Path:
    return CACHE / f"football_{video.stem}.npz"


def _torso_colour(frame: np.ndarray, box) -> np.ndarray | None:
    """Mean Lab colour of the shirt area (upper-middle of the box), ignoring grass-green pixels."""
    x1, y1, x2, y2 = (int(v) for v in box)
    w, h = x2 - x1, y2 - y1
    crop = frame[y1 + int(h * 0.15):y1 + int(h * 0.5), x1 + int(w * 0.25):x2 - int(w * 0.25)]
    if crop.size < 12:
        return None
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    not_grass = ~((hsv[..., 0] > 35) & (hsv[..., 0] < 85) & (hsv[..., 1] > 60))
    if not_grass.sum() < 6:
        return None
    lab = cv2.cvtColor(crop, cv2.COLOR_BGR2LAB)[not_grass].astype(np.float32)
    return lab.mean(axis=0)


def _homography(kp_result) -> np.ndarray | None:
    if kp_result.keypoints is None or len(kp_result.keypoints) == 0:
        return None
    xy = kp_result.keypoints.xy[0].cpu().numpy()
    conf = kp_result.keypoints.conf[0].cpu().numpy() if kp_result.keypoints.conf is not None else np.ones(len(xy))
    ok = conf > PITCH_CONF
    if ok.sum() < 4:
        return None
    pitch = np.array(SoccerPitchConfiguration().vertices, np.float32)[ok]
    h, _ = cv2.findHomography(xy[ok].astype(np.float32), pitch, cv2.RANSAC, 50.0)
    return h


def _assign_teams(track_ids, classes, colours) -> dict:
    """Track id -> team 0/1 from k-means (k=2) on shirt colours of outfield players."""
    sel = [(t, c) for t, k, c in zip(track_ids, classes, colours) if k == PLAYER and c is not None and t >= 0]
    if len(sel) < 4:
        return {}
    data = np.array([c for _, c in sel], np.float32)
    _, labels, _ = cv2.kmeans(data, 2, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.5),
                              5, cv2.KMEANS_PP_CENTERS)
    votes = {}
    for (t, _), lab in zip(sel, labels.ravel()):
        votes.setdefault(t, [0, 0])[int(lab)] += 1
    return {t: int(np.argmax(v)) for t, v in votes.items()}


def _team_colours(frames_colours: list, team_of: dict) -> np.ndarray:
    """Average BGR shirt colour per team (for drawing)."""
    out = []
    for team in (0, 1):
        labs = [c for t, c in frames_colours if team_of.get(t) == team and c is not None]
        if not labs:
            out.append((255, 255, 255))
            continue
        lab = np.clip(np.mean(labs, axis=0), 0, 255).astype(np.uint8)[None, None]
        out.append(tuple(int(v) for v in cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)[0, 0]))
    return np.array(out, np.uint8)


def _ball(frame, players_result, ball_model, device) -> tuple:
    boxes = players_result.boxes
    balls = [(float(c), b) for c, k, b in zip(boxes.conf.tolist(), boxes.cls.tolist(), boxes.xyxy.cpu().numpy())
             if int(k) == BALL]
    if not balls:
        r = ball_model.predict(frame, device=device, imgsz=IMGSZ, conf=0.2, verbose=False)[0]
        balls = [(float(c), b) for c, b in zip(r.boxes.conf.tolist(), r.boxes.xyxy.cpu().numpy())]
    if not balls:
        return (np.nan, np.nan)
    _, b = max(balls, key=lambda x: x[0])
    return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)


def process(video: Path, device: str = "mps") -> Path:
    from ultralytics import YOLO
    players = YOLO(str(MODELS / "football-player-detection.pt"))
    ball_model = YOLO(str(MODELS / "football-ball-detection.pt"))
    pitch = YOLO(str(MODELS / "football-pitch-detection.pt"))
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise SystemExit(f"could not open {video}")
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    rows, balls, homs, colours = [], [], [], []
    last_h, t0, i = None, time.perf_counter(), 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        r = players.track(frame, persist=True, tracker="bytetrack.yaml", device=device, imgsz=IMGSZ,
                          conf=CONF, verbose=False)[0]
        b = r.boxes
        ids = b.id.int().tolist() if b.id is not None else [-1] * len(b)
        for tid, k, c, box in zip(ids, b.cls.int().tolist(), b.conf.tolist(), b.xyxy.cpu().numpy()):
            if k == BALL:
                continue
            col = _torso_colour(frame, box) if k == PLAYER else None
            colours.append((tid, col))
            rows.append((i, tid, k, c, *box))
        balls.append(_ball(frame, r, ball_model, device))
        if i % PITCH_EVERY == 0:
            h = _homography(pitch.predict(frame, device=device, verbose=False)[0])
            last_h = h if h is not None else last_h
        homs.append(last_h if last_h is not None else np.full((3, 3), np.nan))
        i += 1
        rate = i / (time.perf_counter() - t0)
        print(f"\rfootball: frame {i}/{n}  {rate:.1f} fps  eta {(n - i) / max(rate, 1e-6):.0f}s", end="", flush=True)
    print()
    rows_arr = np.array(rows, np.float32).reshape(-1, 8)
    team_of = _assign_teams([t for t, _ in colours], [int(r[2]) for r in rows], [c for _, c in colours])
    teams = np.array([team_of.get(int(r[1]), -1) if int(r[2]) == PLAYER else -1 for r in rows_arr], np.int8)
    CACHE.mkdir(exist_ok=True)
    out = cache_path(video)
    np.savez_compressed(out, rows=rows_arr, teams=teams, ball=np.array(balls, np.float32),
                        homography=np.array(homs, np.float32), fps=np.float32(fps),
                        team_colours=_team_colours(colours, team_of), frames=np.int32(i))
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m cvspeedrun.offline.football <video>")
    print("saved", process(Path(sys.argv[1])))
