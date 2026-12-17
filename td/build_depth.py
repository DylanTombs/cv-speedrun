"""TouchDesigner: a video as a 3D point cloud you turn with your hands. In the Textport:
    import runpy; runpy.run_path('/Users/dylantombs/cv-speedrun/td/build_depth.py')
Put the clip at videos/depth.mp4 and run `./run prepare depth` once for its depth video. Without a depth video the
clip's brightness stands in. Reads /project1/cvs_hands/out. Right hand: moving and twisting turn the cloud, pulling
closer zooms. Left hand: finger spread = depth, pinch = burst. Custom parameters on /project1/cvs_depth: Clip,
Depthclip, Points and Edgecut (lower removes more of the stretched points round outlines).

Started from td/build_tree.py and Derivative's OP Snippets: pointgeneratorPOP (points) and glslPOP (per-point maths).
Python only builds the network.
"""
import importlib
import math
import os
import sys

import td

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tdkit  # noqa: E402

importlib.reload(tdkit)
from tdkit import H, HANDS, ORTHO_W, REPO, W, container, ensure_root, expr, finish, issues, mk, setp, text_dat, wire  # noqa: E402

SHADERS = os.path.join(HERE, "depth")
HOMES = (REPO, os.path.expanduser("~/cv-speedrun"))         # git worktrees don't hold the videos
EXTENSIONS = (".mp4", ".mov", ".m4v", ".mkv")
POINTS, MAX_POINTS = 500_000, 2_000_000
EYE = 24.0                                   # camera distance, same as cloud.glsl
DEPTH_START, DEPTH_RANGE, SPREAD_FULL = 2.0, (0.6, 4.0), 0.9     # a wide open hand reads about 0.9 live
EDGE_CUT = 0.45                              # units of depth between close neighbours that count as an outline
ORBIT_X, ORBIT_Y = 9.0, 7.0                  # degrees of turn per unit of hand movement
SWAY = 7.0                                   # degrees of slow drift while nobody holds it
FONT = "Helvetica"
IDLE = {"move_zoom": 1, "control_spread": 0.6}
NEEDED = ["td_x", "td_y", "move_zoom", "td_rx", "td_ry", "td_rz", "move_holding", "control_active", "control_spread",
          "control_pinch", "control_taps"]


def find_files():
    """(clip, depth video), each '' when missing."""
    for home in HOMES:
        for ext in EXTENSIONS:
            clip = os.path.join(home, "videos", "depth" + ext)
            if os.path.exists(clip):
                depth = os.path.join(home, "cache", "depth_depth_depth.mp4")
                if not os.path.exists(depth):
                    issues.append("no depth video yet, brightness stands in: run ./run prepare depth, then rebuild")
                    depth = ""
                return clip, depth
    issues.append("no videos/depth.mp4 yet: showing a test picture")
    return os.path.join(td.app.samplesFolder, "Map", "Banana.tif"), ""


def parameters(comp):
    page = comp.appendCustomPage("Depth Cloud")
    clip, depth = find_files()
    page.appendFile("Clip", label="Clip")[0].val = clip
    page.appendFile("Depthclip", label="Depth Clip")[0].val = depth
    points = page.appendInt("Points", label="Points")[0]
    points.min, points.max, points.clampMin, points.clampMax = 1000, MAX_POINTS, True, True
    points.normMin, points.normMax = 1000, MAX_POINTS
    points.default = points.val = POINTS
    cut = page.appendFloat("Edgecut", label="Edge Cut")[0]
    cut.default = cut.val = EDGE_CUT


# ---------------------------------------------------------------- hands -> controls

def one(comp, name, value, x, y):
    c = mk(comp, "constantCHOP", name, x, y)
    setp(c, const0name=name)
    expr(c, const0value=value)
    return c


def hand_input(comp):
    source = f"{HANDS}/out"
    if td.op(source) is None:
        idle = mk(comp, "constantCHOP", "no_hands", -2, 0)
        idle.seq.const.numBlocks = len(NEEDED)
        for i, name in enumerate(NEEDED):
            setp(idle, **{f"const{i}name": name, f"const{i}value": IDLE.get(name, 0)})
        source = idle.path
        issues.append("no /project1/cvs_hands: run td/build_hands.py first, then rebuild this")
    hands = mk(comp, "selectCHOP", "hands_in", -1, 0)
    setp(hands, chops=source, channames=" ".join(NEEDED))
    return hands


def controls(comp, hands):
    """amount = depth (kept during a pinch, which closes the fingers), free = 1 while nobody holds it, since = burst clock."""
    lo, hi = DEPTH_RANGE
    target = one(comp, "amount_target", f"{lo} + min(max(op('hands_in')['control_spread'] / {SPREAD_FULL}, 0), 1) * {hi - lo} "
                 f"if op('hands_in')['control_active'] else {DEPTH_START}", 0, 0)
    keep = mk(comp, "holdCHOP", "amount_held", 1, 0)
    setp(keep, sample="whileoff")
    wire(target, keep, 0)
    wire(one(comp, "pinching", "op('hands_in')['control_pinch']", 0, 1), keep, 1)
    amount = mk(comp, "lagCHOP", "amount", 2, 0)
    setp(amount, lag1=0.35, lag2=0.35)
    wire(keep, amount)
    free = mk(comp, "lagCHOP", "free", 1, 2)
    setp(free, lag1=2.5, lag2=0.5)
    wire(one(comp, "let_go", "1 - op('hands_in')['move_holding']", 0, 2), free)
    taps = mk(comp, "selectCHOP", "taps", 0, 3)
    setp(taps, chops=hands.path, channames="control_taps")
    tapped = mk(comp, "slopeCHOP", "tapped", 1, 3)
    wire(taps, tapped)
    since = mk(comp, "speedCHOP", "since_tap", 2, 3)            # starts at 0, so the cloud gathers itself when it opens
    setp(since, limittype="clamp", min=0, max=30)
    wire(one(comp, "one", "1", 0, 4), since, 0)
    wire(tapped, since, 1)


# ---------------------------------------------------------------- video -> points

def movie(comp, name, parameter, x, y):
    """Both videos are told which second to show, so colour and depth can't drift apart."""
    m = mk(comp, "moviefileinTOP", name, x, y)
    expr(m, file=f"parent().par.{parameter}")
    setp(m, playmode="specify", indexunit="seconds", textendleft="cycle", textendright="cycle")
    expr(m, index="absTime.seconds")
    return m


def videos(comp):
    clip, depth = movie(comp, "clip", "Clip", 0, 6), movie(comp, "depth_clip", "Depthclip", 0, 8)
    bright = mk(comp, "blurTOP", "brightness", 1, 7)            # stands in until there is a depth video
    setp(bright, size=40, extend="hold")
    wire(clip, bright)
    pick = mk(comp, "switchTOP", "depth_pick", 2, 7)
    wire(bright, pick, 0)
    wire(depth, pick, 1)
    expr(pick, index="1 if parent().par.Depthclip.eval() else 0")
    smooth = mk(comp, "blurTOP", "depth", 3, 7)                 # 8-bit depth has steps that show up as layers
    setp(smooth, size=5, extend="hold", format="rgba16float")
    wire(pick, smooth)
    return clip, smooth


ASPECT = "op('clip').width / max(op('clip').height, 1)"
ROWS = f"max(int((parent().par.Points / ({ASPECT})) ** 0.5), 2)"
COLUMNS = f"max(int(parent().par.Points / {ROWS}), 2)"
HAND = "op('hands_in')['{}']"
DRIFT = "op('free')[0] * {} * __import__('math').sin(absTime.seconds * {})"
UNIFORMS = {
    "uGrid": [COLUMNS, ROWS, ASPECT, "parent().par.Edgecut"],
    "uPose": [f"{HAND.format('td_rx')} - {HAND.format('td_y')} * {ORBIT_Y} + {DRIFT.format(SWAY * 0.4, 0.37)}",
              f"{HAND.format('td_ry')} + {HAND.format('td_x')} * {ORBIT_X} + {DRIFT.format(SWAY, 0.5)}",
              HAND.format("td_rz"), HAND.format("move_zoom")],
    "uLive": ["op('amount')[0]", "op('since_tap')[0]", "absTime.seconds", "0"],
}


def cloud(comp, clip, depth):
    points = mk(comp, "pointgeneratorPOP", "points", 3, 5)
    setp(points, shape="box", normal="none")
    expr(points, numpoints=f"{COLUMNS} * {ROWS}")
    g = mk(comp, "glslPOP", "cloud", 4, 5)
    code = open(os.path.join(SHADERS, "cloud.glsl")).read()
    setp(g, computedat=text_dat(comp, "cloud_code", code, 4, 6).path, outputattrs="P Color PointScale")
    g.seq.attr.numBlocks = 2
    setp(g, attr0name="color", attr1name="pointscale")
    g.seq.sampler.numBlocks = 2
    setp(g, sampler0name="uColour", sampler0top=clip.path, sampler0filter="linear", sampler1name="uDepth", sampler1top=depth.path,
         sampler1filter="linear")
    g.seq.vec.numBlocks = len(UNIFORMS)
    for i, (name, parts) in enumerate(UNIFORMS.items()):
        setp(g, **{f"vec{i}name": name, f"vec{i}type": "vec4"})
        expr(g, **{f"vec{i}value{a}": e for a, e in zip("xyzw", parts)})
    wire(points, g)
    return g


def draw(comp, points):
    disc = mk(comp, "glslTOP", "disc", 5, 8)
    setp(disc, pixeldat=text_dat(comp, "disc_code", open(os.path.join(SHADERS, "disc.glsl")).read(), 5, 9).path,
         outputresolution="custom", resolutionw=64, resolutionh=64)
    mat = mk(comp, "pointspriteMAT", "solid_points", 5, 7)      # solid, not additive: near points hide far ones
    setp(mat, colormap=disc.path, pointsize=1, sizingmodel="constatten", attenpscale=0, alphatest=True, alphafunc="greater",
         alphathreshold=0.5)
    geo = mk(comp, "geometryCOMP", "cloud_geo", 5, 5)
    for c in list(geo.children):
        c.destroy()
    inside = mk(geo, "selectPOP", "points", 0, 0)
    setp(inside, pop=points.path)
    inside.render = inside.display = True
    setp(geo, material=mat.path)
    cam = mk(comp, "cameraCOMP", "cam", 5, 6)
    setp(cam, tz=EYE, fov=2 * math.degrees(math.atan(ORTHO_W / 2 / EYE)), far=100)
    render = mk(comp, "renderTOP", "render", 6, 5)
    setp(render, camera=cam.path, geometry=geo.path, outputresolution="custom", resolutionw=W, resolutionh=H, bgcolorr=0.016,
         bgcolorg=0.018, bgcolorb=0.024, bgcolora=1, antialias="aa4")
    return render


# ---------------------------------------------------------------- words

def text(comp, name, x, y, size, align, left, top, value=None, formula=None, weight="Light"):
    t = mk(comp, "textTOP", name, x, y)
    setp(t, font=FONT, typeface=weight, fontsizexunit="pixels", fontsizex=size, alignx=align, aligny="top", positionx=left,
         positiony=-top, linespacing=6, bgalpha=0, outputresolution="custom", resolutionw=W, resolutionh=H)
    if formula:
        expr(t, text=formula)
    else:
        setp(t, text=value)
    return t


def words(comp):
    title = text(comp, "title", 6, 8, 34, "left", 28, 30, "Depth Point Cloud")
    names = text(comp, "param_names", 6, 9, 16, "left", 30, 88, "points\nz from\ndepth")
    values = text(comp, "param_values", 6, 10, 16, "left", 100, 88, formula=(
        f"f\"{{{COLUMNS} * {ROWS}:,}}\\n{{'midas small' if parent().par.Depthclip.eval() else 'brightness'}}\\n{{op('amount')[0].eval():.2f}}\""))
    readouts = text(comp, "readouts", 6, 11, 16, "right", -30, 88, weight="Regular", formula=(
        "'+ MOVE_HAND: ' + ('HOLDING' if op('hands_in')['move_holding'] else 'NONE') + "
        "f\"\\n+ ZOOM: x{op('hands_in')['move_zoom'].eval():.2f}\" + "
        f"f\"\\n+ TURN: {{{UNIFORMS['uPose'][1]}:.0f}}\u00b0\" + "
        "'\\n+ CONTROL_HAND: ' + ('ACTIVE' if op('hands_in')['control_active'] else 'NONE') + '\\n+ PINCH TO BURST'"))
    stack = mk(comp, "compositeTOP", "words", 7, 9)
    setp(stack, operand="add", outputresolution="custom", resolutionw=W, resolutionh=H)
    for i, t in enumerate((title, names, values, readouts)):
        wire(t, stack, i)
    return stack


def picture(comp, render, stack):
    shadow = mk(comp, "blurTOP", "words_shadow", 7, 10)
    setp(shadow, size=16)
    wire(stack, shadow)
    frame = mk(comp, "glslTOP", "frame", 7, 5)
    setp(frame, pixeldat=text_dat(comp, "frame_code", open(os.path.join(SHADERS, "frame.glsl")).read(), 7, 6).path,
         outputresolution="custom", resolutionw=W, resolutionh=H)
    for i, layer in enumerate((render, stack, shadow)):
        wire(layer, frame, i)
    return frame


def build(viewer=True):
    ensure_root()
    comp = container("cvs_depth")
    comp.nodeX, comp.nodeY = 440, -600
    parameters(comp)
    controls(comp, hand_input(comp))
    render = draw(comp, cloud(comp, *videos(comp)))
    return finish(comp, picture(comp, render, words(comp)), "depth cloud", 8, 5, viewer=viewer)


if __name__ in ("__main__", "<run_path>"):
    build()
