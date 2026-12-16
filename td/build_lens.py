"""TouchDesigner: the hand lens. Run in the Textport:
    import runpy; runpy.run_path('/Users/dylantombs/cv-speedrun/td/build_lens.py')
Needs `./run osc` running. Frame a quad with both thumbs + index fingers; press E (TouchDesigner
in front, after build_all) to cycle acid / dither / glitch / neon.
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tdkit  # noqa: E402

importlib.reload(tdkit)
from tdkit import camera_feed, ch, container, expr, finish, hands, mk, setp, text_dat, wire  # noqa: E402


def build(viewer=True):
    hands()
    comp = container("cvs_lens")
    feed = camera_feed(comp, 1.0, 0, 0)
    shader = text_dat(comp, "lens_pixel", open(os.path.join(HERE, "shaders", "lens.glsl")).read(), 3, 1)
    glsl = mk(comp, "glslTOP", "lens", 3, 0)
    setp(glsl, pixeldat=shader.path)
    wire(feed, glsl)
    for i, (name, chans) in enumerate([("uC01", ("lens_c0x", "lens_c0y", "lens_c1x", "lens_c1y")),
                                       ("uC23", ("lens_c2x", "lens_c2y", "lens_c3x", "lens_c3y")),
                                       ("uParams", ("lens_active", None, None, None))]):
        setp(glsl, **{f"vec{i}name": name})
        for axis, chan in zip("xyzw", chans):
            if chan:
                expr(glsl, **{f"vec{i}value{axis}": ch(chan)})
        if name == "uParams":
            expr(glsl, **{f"vec{i}valuey": tdkit.state("lens_effect"), f"vec{i}valuez": "absTime.seconds"})
    finish(comp, glsl, "lens", 4, 0, viewer=viewer)


if __name__ in ("__main__", "<run_path>"):
    build()
