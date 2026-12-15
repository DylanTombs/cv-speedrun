"""`./run prepare`: process the clips in videos/ once so the app can play them back in real time.

  videos/football.mp4 -> football detection, tracking, teams, pitch radar (~0.5 s / frame)
  videos/depth.mp4    -> flicker-free depth (~10 ms / frame)
Pass `football` or `depth` to prepare just one.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VIDEOS = ROOT / "videos"
EXTS = (".mp4", ".mov", ".m4v", ".mkv")


def find_video(name: str) -> Path | None:
    for ext in EXTS:
        p = VIDEOS / f"{name}{ext}"
        if p.exists():
            return p
    return None


def main(args: list) -> None:
    jobs = args or ["depth", "football"]
    for job in jobs:
        if job not in ("depth", "football"):
            raise SystemExit(f"unknown job '{job}' (use football or depth)")
        video = find_video(job)
        if video is None:
            print(f"skip {job}: put a clip at videos/{job}.mp4")
            continue
        if job == "depth":
            from .depth import process
        else:
            from .football import process
        print(f"{job}: {video.name}")
        print("saved", process(video))
