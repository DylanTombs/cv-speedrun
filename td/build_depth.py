"""TouchDesigner: your clip as a hand-controlled 3D point cloud. Run in the Textport:
    import runpy; runpy.run_path('/Users/dylantombs/cv-speedrun/td/build_depth.py')
Needs videos/depth.mp4 prepared (`./run prepare depth` also writes the depth video) and `./run osc`.
Right hand: rotate / zoom the cloud. Left hand: spread = depth strength, pinch = burst.
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tdkit  # noqa: E402

importlib.reload(tdkit)
from tdkit import (REPO, bloom, ch, container, dot_geo, every_frame, expr, finish, glow_mat, hands, issues,  # noqa: E402
                   mk, ortho_camera, render, setp, text_dat, wire)

GRID_W, GRID_H = 160, 90


def find_clip():
    for ext in (".mp4", ".mov", ".m4v", ".mkv"):
        clip = os.path.join(REPO, "videos", "depth" + ext)
        if os.path.exists(clip):
            return clip
    return None


def movie(comp, name, path, x, y):
    m = mk(comp, "moviefileinTOP", name, x, y)
    setp(m, file=path)
    small = mk(comp, "resolutionTOP", f"small_{name}", x + 1, y)
    setp(small, outputresolution="custom", resolutionw=GRID_W, resolutionh=GRID_H)
    wire(m, small)
    return small


def build(viewer=True):
    hands()
    comp = container("cvs_depth")
    clip = find_clip()
    depth_vid = os.path.join(REPO, "cache", "depth_depth_depth.mp4") if clip else None
    if clip:
        depth_vid = os.path.join(REPO, "cache", f"depth_{os.path.splitext(os.path.basename(clip))[0]}_depth.mp4")
    if not clip or not os.path.exists(depth_vid):
        issues.append("missing videos/depth.mp4 or its depth video: run ./run prepare depth, then rebuild")
    movie(comp, "color", clip or "", 0, 0)
    movie(comp, "depth", depth_vid or "", 0, 1)
    cb = text_dat(comp, "cloud_callbacks", open(os.path.join(HERE, "callbacks", "cloud.py")).read(), 2, 2)
    cloud = mk(comp, "scriptCHOP", "cloud", 2, 0)
    setp(cloud, callbacks=cb.path)
    every_frame(comp, [cloud], 2, 4, show_index=3)
    mat = glow_mat(comp, "glow", 3, 1)
    setp(mat, destblend="oneminussrcalpha")  # normal blending: keep the video colours true
    geo = dot_geo(comp, "points", cloud, 0.055, mat, 3, 0)
    expr(geo, rx=ch("td_rx"), ry=ch("td_ry"), rz=ch("td_rz"), scale=ch("move_zoom"))
    cam = ortho_camera(comp, 4, 1)
    r = render(comp, [geo], cam, 4, 0)
    glow = bloom(comp, r, 5, 0)
    finish(comp, glow, "depth cloud", 7, 0, viewer=viewer)


if __name__ in ("__main__", "<run_path>"):
    build()
