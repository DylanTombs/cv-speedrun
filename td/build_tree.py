"""TouchDesigner: particle Christmas tree in your hands. Run in the Textport:
    import runpy; runpy.run_path('/Users/dylantombs/cv-speedrun/td/build_tree.py')
Needs `./run osc` running. Left hand: spread fingers to build the tree from a spark (bottom -> top),
pinch to light it up (wave + star). Right hand: move / pull-zoom / twist it. Snow falls over everything.
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tdkit  # noqa: E402

importlib.reload(tdkit)
from tdkit import (bloom, camera_feed, ch, composite_add, container, dot_geo, every_frame, expr, finish,  # noqa: E402
                   glow_mat, hands, mk, ortho_camera, render, setp, text_dat)


def build(viewer=True):
    hands()
    comp = container("cvs_tree")
    tcb = text_dat(comp, "tree_callbacks", open(os.path.join(HERE, "callbacks", "tree.py")).read(), 0, 1)
    tree = mk(comp, "scriptCHOP", "tree", 0, 0)
    setp(tree, callbacks=tcb.path)
    scb = text_dat(comp, "snow_callbacks", open(os.path.join(HERE, "callbacks", "snow.py")).read(), 0, 3)
    snow = mk(comp, "scriptCHOP", "snow", 0, 2)
    setp(snow, callbacks=scb.path)
    every_frame(comp, [tree, snow], 0, 5, show_index=1)
    mat = glow_mat(comp, "glow", 1, 1)
    tgeo = dot_geo(comp, "tree_geo", tree, 0.014, mat, 1, 0)
    expr(tgeo, tx=ch("td_x"), ty=ch("td_y"), rx=ch("td_rx"), ry=f"{ch('td_ry')} + absTime.seconds * 12",
         rz=ch("td_rz"), scale=f"2.4 * {ch('move_zoom')}")
    sgeo = dot_geo(comp, "snow_geo", snow, 0.03, mat, 1, 2)
    cam = ortho_camera(comp, 2, 1)
    r = render(comp, [tgeo, sgeo], cam, 2, 0)
    glow = bloom(comp, r, 3, 0)
    feed = camera_feed(comp, 0.5, 0, 7)
    out = composite_add(comp, glow, feed, 5, 0)
    finish(comp, out, "tree", 6, 0, viewer=viewer)


if __name__ in ("__main__", "<run_path>"):
    build()
