"""TouchDesigner: Lorenz attractor you hold. Run in the Textport:
    import runpy; runpy.run_path('/Users/dylantombs/cv-speedrun/td/build_attractor.py')
Needs `./run osc` running. Right hand: move / pull-zoom / twist / fist lets go.
Left hand: spread = rho (chaos), dial = time speed, pinch = butterfly twin.
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tdkit  # noqa: E402

importlib.reload(tdkit)
from tdkit import (bloom, camera_feed, ch, composite_add, container, dot_geo, every_frame, expr, finish,  # noqa: E402
                   glow_mat, hands, mk, ortho_camera, render, setp, text_dat, wire)


def hand_transform(geo, base_scale):
    expr(geo, tx=ch("td_x"), ty=ch("td_y"), rx=ch("td_rx"), ry=ch("td_ry"), rz=ch("td_rz"),
         scale=f"{base_scale} * {ch('move_zoom')}")


def build(viewer=True):
    hands()
    comp = container("cvs_attractor")
    cb = text_dat(comp, "lorenz_callbacks", open(os.path.join(HERE, "callbacks", "lorenz.py")).read(), 0, 1)
    lor = mk(comp, "scriptCHOP", "lorenz", 0, 0)
    setp(lor, callbacks=cb.path)
    every_frame(comp, [lor], 0, 3, show_index=0)
    mat = glow_mat(comp, "glow", 1, 1)
    setp(mat, colorr=0.28, colorg=0.28, colorb=0.28)
    trail = dot_geo(comp, "trail", lor, 0.007, mat, 1, 0)
    hand_transform(trail, 2.2)
    box = mk(comp, "geometryCOMP", "box", 1, 2)
    for c in list(box.children):
        c.destroy()
    b = mk(box, "boxSOP", "cube", 0, 0)
    setp(b, sizex=2, sizey=2, sizez=2)
    b.render = b.display = True
    wmat = mk(comp, "wireframeMAT", "wire", 2, 2)
    setp(wmat, colorr=0.45, colorg=0.45, colorb=0.45)
    setp(box, material=wmat.path)
    hand_transform(box, 2.2)
    cam = ortho_camera(comp, 2, 1)
    r = render(comp, [trail, box], cam, 2, 0)
    glow = bloom(comp, r, 3, 0)
    feed = camera_feed(comp, 0.45, 0, 5)
    out = composite_add(comp, glow, feed, 5, 0)
    finish(comp, out, "attractor", 6, 0, viewer=viewer)


if __name__ in ("__main__", "<run_path>"):
    build()
