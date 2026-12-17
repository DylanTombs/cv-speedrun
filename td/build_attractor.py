"""TouchDesigner: the Lorenz attractor, held in your hands. In the Textport:
    import runpy; runpy.run_path('/Users/dylantombs/cv-speedrun/td/build_attractor.py')
Reads /project1/cvs_hands/out. Right hand: move, pull to zoom, twist and turn; a fist lets go. Left hand: finger
spread = rho (below about 24.74 the butterfly collapses into a spiral), wrist dial = time speed 0-3x, pinch = a twin
that starts 0.001 away. The Webcam parameter on /project1/cvs_attractor sets how bright the camera is.

Started from td/build_tree.py and Derivative's OP Snippets: feedbackPOP (the loop) and glslPOP (per-point maths).
Python only builds the network; the shaders in td/attractor/ integrate and draw.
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
from tdkit import H, HANDS, ORTHO_W, W, container, ensure_root, expr, finish, issues, mk, setp, text_dat, wire  # noqa: E402

SHADERS = os.path.join(HERE, "attractor")
VIDEO = "/project1/MediaPipe/video"
FPS = 60
SIGMA, BETA, DT = 10.0, 8.0 / 3.0, 0.005
RHO_START, RHO_RANGE, RHO_CHAOS = 28.0, (12.0, 38.0), 24.74
SPREAD_FULL = 0.9                            # a wide open hand reads about 0.9 live
STEPS, MAX_STEPS = 10, 40                    # RK4 steps per frame at speed 1; the most in one frame
TRAIL, TWIN, TRACERS = 6000, 3000, 3
TWIN_OFFSET, TWIN_LIFE, NO_TWIN = 1e-3, 15.0, 1000.0
LOW, HIGH = (-25.0, -33.0, 0.0), (25.0, 33.0, 65.0)          # axis ranges for x, y, z: room for rho = 38
TICKS = ((-20, -10, 0, 10, 20), (-30, -15, 0, 15, 30), (0, 10, 20, 30, 40, 50, 60))
EYE, SIZE = 24.0, 2.65                       # camera distance; half the box, in scene units at zoom 1
PITCH, YAW = 14.0, -28.0                     # resting view in degrees
LINE_PIXELS, HEAD_PIXELS = 1.9, 20
LABEL_W, LABEL_H = 48, 20
FONT = "Helvetica"                           # Helvetica Neue does not load in this build
COLOURS = {"OLD": (0.05, 0.42, 0.62), "NEW": (0.62, 0.13, 0.95), "TWIN_OLD": (0.50, 0.17, 0.02), "TWIN_NEW": (1.0, 0.62, 0.18),
           "EDGE": (0.17, 0.17, 0.18), "GRID": (0.045, 0.045, 0.05), "HELD": (1.0, 0.26, 0.03)}
IDLE = {"move_zoom": 1, "control_spread": 0.6}
NEEDED = ["td_x", "td_y", "move_zoom", "td_rx", "td_ry", "td_rz", "move_holding", "control_active", "control_spread",
          "control_dial", "control_pinch", "control_taps"]


# ---------------------------------------------------------------- shaders

def tick_labels():
    """(text, axis, position -1..1, pixels from the edge, has a tick mark) for every number and axis name."""
    rows = []
    for axis, values in enumerate(TICKS):
        rows += [(str(v), axis, (v - LOW[axis]) / (HIGH[axis] - LOW[axis]) * 2 - 1, 17, 1) for v in values]
        rows.append(("xyz"[axis], axis, 0.0, 42, 0))
    return rows


def constants():
    def vec(v):
        return f"vec{len(v)}({', '.join(repr(float(x)) for x in v)})"

    floats = {"SIGMA": SIGMA, "BETA": BETA, "DT": DT, "TWIN_OFFSET": TWIN_OFFSET, "TWIN_LIFE": TWIN_LIFE, "NO_TWIN": NO_TWIN,
              "EYE": EYE, "SIZE": SIZE, "LINE_PIXELS": LINE_PIXELS, "PIXEL": ORTHO_W / W}
    labels = tick_labels()
    ints = {"TRAIL": TRAIL, "TWIN": TWIN, "MAX_STEPS": MAX_STEPS, "LABELS": len(labels)}
    vecs = {"LOW": LOW, "HIGH": HIGH, **COLOURS}
    lines = [f"const float {k} = {float(v)!r};" for k, v in floats.items()] + [f"const int {k} = {v};" for k, v in ints.items()]
    lines += [f"const vec3 {k} = {vec(v)};" for k, v in vecs.items()]
    lines.append(f"const vec2 LABEL = {vec((LABEL_W, LABEL_H))};")
    lines.append(f"const vec4 TICKS[{len(labels)}] = vec4[]({', '.join(vec(row[1:]) for row in labels)});")
    return "\n".join(lines)


def shader(name):
    read = [open(os.path.join(SHADERS, f"{part}.glsl")).read() for part in ("common", name)]
    return "\n".join([constants(), *read])


HAND = "op('hands_in')['{}']"
POSE = {"uPose": [HAND.format("td_x"), HAND.format("td_y"), "0", HAND.format("move_zoom")],
        "uRot": [f"{PITCH} + " + HAND.format("td_rx"), f"{YAW} + " + HAND.format("td_ry"), HAND.format("td_rz"), "0"]}
LOOK = {"uLook": ["op('held')[0]", "0", "0", "0"]}


def uniforms(o, values):
    o.seq.vec.numBlocks = len(values)
    for i, (name, parts) in enumerate(values.items()):
        setp(o, **{f"vec{i}name": name})
        if hasattr(o.par, f"vec{i}type"):
            setp(o, **{f"vec{i}type": "vec4"})
        expr(o, **{f"vec{i}value{a}": e for a, e in zip("xyzw", parts)})


def glsl_pop(comp, name, source, created, x, y, values=None, second=None, outputs=None):
    """GLSL POP. `created` = new attributes and their sizes; `second` = a POP the shader reads as input 1."""
    g = mk(comp, "glslPOP", name, x, y)
    setp(g, computedat=text_dat(comp, f"{name}_code", shader(name), x, y + 1).path,
         outputattrs=outputs or " ".join(["P", *created]))
    g.seq.attr.numBlocks = max(len(created), 1)
    for i, (attr, size) in enumerate(created.items()):
        known = {"Color": "color", "PointScale": "pointscale", "Tex": "tex"}.get(attr)
        setp(g, **{f"attr{i}name": known or "custom"})
        if known is None:
            setp(g, **{f"attr{i}customname": attr, f"attr{i}type": "float", f"attr{i}numcomps": str(size)})
    if values:
        uniforms(g, values)
    wire(source, g)
    if second is not None:
        setp(g, input0pops=second.path)
    return g


# ---------------------------------------------------------------- hands -> controls

def hand_input(comp):
    live = td.op(f"{HANDS}/out") is not None
    source = f"{HANDS}/out"
    if not live:
        idle = mk(comp, "constantCHOP", "no_hands", -2, 0)
        idle.seq.const.numBlocks = len(NEEDED)
        for i, name in enumerate(NEEDED):
            setp(idle, **{f"const{i}name": name, f"const{i}value": IDLE.get(name, 0)})
        source = idle.path
        issues.append("no /project1/cvs_hands: run td/build_hands.py first, then rebuild this")
    setp(mk(comp, "selectCHOP", "hands_in", -1, 0), chops=source, channames=" ".join(NEEDED))


def one(comp, name, value, x, y):
    c = mk(comp, "constantCHOP", name, x, y)
    setp(c, const0name=name)
    expr(c, const0value=value)
    return c


def controls(comp):
    """rho (kept during a pinch, which closes the fingers; back to the start value once the left hand leaves), time speed, held."""
    lo, hi = RHO_RANGE
    target = one(comp, "rho_target", f"{lo} + min(max(op('hands_in')['control_spread'] / {SPREAD_FULL}, 0), 1) * {hi - lo} "
                 f"if op('hands_in')['control_active'] else {RHO_START}", 0, 0)
    frozen = one(comp, "rho_frozen", "op('hands_in')['control_pinch']", 0, 1)
    keep = mk(comp, "holdCHOP", "rho_held", 1, 0)
    setp(keep, sample="whileoff")
    wire(target, keep, 0)
    wire(frozen, keep, 1)
    rho = mk(comp, "lagCHOP", "rho", 2, 0)
    setp(rho, lag1=0.35, lag2=0.35)
    wire(keep, rho)
    one(comp, "speed", "max(1 + op('hands_in')['control_dial'] * (2 if op('hands_in')['control_dial'] > 0 else 1), 0) "
        "if op('hands_in')['control_active'] else 1", 0, 2)
    held = mk(comp, "lagCHOP", "held", 1, 2)
    setp(held, lag1=0.12, lag2=0.25)
    wire(one(comp, "holding", "op('hands_in')['move_holding']", 0, 3), held)


# ---------------------------------------------------------------- simulation and drawing

def simulate(comp):
    points = mk(comp, "pointgeneratorPOP", "points", 0, 5)
    setp(points, shape="box", normal="none", numpoints=TRAIL + TWIN + TRACERS)
    rest = glsl_pop(comp, "rest", points, {"State": 4}, 1, 5)
    loop = mk(comp, "feedbackPOP", "loop", 2, 5)
    wire(rest, loop)
    seconds = "min(absTime.stepSeconds, 0.1)"
    sim = glsl_pop(comp, "sim", loop, {}, 3, 5, outputs="P State", values={
        "uStep": [f"{STEPS * FPS} * op('speed')[0] * {seconds}", "op('rho')[0]", seconds, HAND.format("control_taps")]})
    setp(loop, targetpop=sim.path)
    return sim


def soft_texture(comp, name, code, w, h, x, y):
    t = mk(comp, "glslTOP", name, x, y)
    setp(t, pixeldat=text_dat(comp, f"{name}_code", code, x, y + 1).path, format="rgba16float", outputresolution="custom",
         resolutionw=w, resolutionh=h)
    return t


def additive(o):
    setp(o, blending=True, srcblend="one", destblend="one", depthtest=False, depthwriting=False)
    return o


def geometry(comp, name, points, mat, x, y):
    geo = mk(comp, "geometryCOMP", name, x, y)
    for c in list(geo.children):
        c.destroy()
    inside = mk(geo, "selectPOP", "points", 0, 0)
    setp(inside, pop=points.path)
    inside.render = inside.display = True
    setp(geo, material=mat.path)
    return geo


def axis_box(comp):
    """Line list: the 12 edges (no Face) and the grid lines of all six panes (Face = which way the pane looks)."""
    lines = []
    for axis in range(3):
        b, c = (axis + 1) % 3, (axis + 2) % 3
        for sb in (-1, 1):
            for sc in (-1, 1):
                ends = [{axis: s, b: sb, c: sc} for s in (-1, 1)]
                lines.append((ends, {}))
            for along, tick in ((axis, c), (c, axis)):                 # pane b = sb, gridded both ways
                for v in TICKS[tick]:
                    t = (v - LOW[tick]) / (HIGH[tick] - LOW[tick]) * 2 - 1
                    if abs(t) < 0.999:
                        lines.append(([{along: s, b: sb, tick: t} for s in (-1, 1)], {b: sb}))
    points = mk(comp, "tableDAT", "box_points", 0, 8)
    prims = mk(comp, "tableDAT", "box_lines", 0, 9)
    points.clear()
    prims.clear()
    points.appendRow(["P(0)", "P(1)", "P(2)", "Face(0)", "Face(1)", "Face(2)"])
    prims.appendRow(["vertices"])
    for n, (ends, face) in enumerate(lines):
        for end in ends:
            points.appendRow([end[i] for i in range(3)] + [face.get(i, 0) for i in range(3)])
        prims.appendRow([f"{2 * n} {2 * n + 1}"])
    pop = mk(comp, "dattoPOP", "box_rest", 1, 8)
    setp(pop, pointsdat=points.path, primitivesdat=prims.path, primtype="lines", primverticescol="vertices",
         cnvrtallpointcols=True)
    return glsl_pop(comp, "box", pop, {"Color": 4}, 3, 8, {**POSE, **LOOK})


PROFILE = "out vec4 fragColor;\nvoid main() { float d = abs(vUV.t - .5) * 2.; fragColor = TDOutputSwizzle(vec4(exp(-d * d * 5.) * smoothstep(1., .7, d))); }"


def draw(comp, sim):
    grid = mk(comp, "gridPOP", "ribbon_grid", 3, 4)
    setp(grid, rows=2, cols=TRAIL + TWIN + 6, normal="none", texture="point")
    ribbon = glsl_pop(comp, "ribbon", grid, {"Color": 4}, 4, 4, {**POSE, **LOOK}, second=sim, outputs="P Color Tex")
    spots = mk(comp, "pointgeneratorPOP", "head_points", 3, 6)
    setp(spots, shape="box", normal="none", numpoints=2 + TRACERS)
    heads = glsl_pop(comp, "heads", spots, {"Color": 4, "PointScale": 1, "Info": 4}, 4, 6, POSE, second=sim)
    line_mat = additive(mk(comp, "constantMAT", "line_glow", 5, 5))
    setp(line_mat, colormap=soft_texture(comp, "line_profile", PROFILE, 4, 64, 4, 10).path)
    head_mat = additive(mk(comp, "pointspriteMAT", "head_glow", 5, 7))
    dot = open(os.path.join(SHADERS, "dot.glsl")).read()
    setp(head_mat, colormap=soft_texture(comp, "soft_dot", dot, 64, 64, 5, 10).path, pointsize=HEAD_PIXELS,
         sizingmodel="constatten", attenpscale=0)
    box_mat = additive(mk(comp, "lineMAT", "box_line", 5, 9))
    setp(box_mat, widthnear=1.3, widthfar=1.3)
    geos = [geometry(comp, "box_geo", axis_box(comp), box_mat, 5, 8), geometry(comp, "ribbon_geo", ribbon, line_mat, 5, 4),
            geometry(comp, "heads_geo", heads, head_mat, 5, 6)]
    cam = mk(comp, "cameraCOMP", "cam", 6, 6)
    setp(cam, tz=EYE, fov=2 * math.degrees(math.atan(ORTHO_W / 2 / EYE)), far=100)
    render = mk(comp, "renderTOP", "render", 6, 5)
    setp(render, camera=cam.path, geometry=" ".join(g.path for g in geos), outputresolution="custom", resolutionw=W,
         resolutionh=H, bgcolora=0, antialias="aa4", format="rgba16float")
    return render, heads


# ---------------------------------------------------------------- words

def text(comp, name, x, y, size, align, left, top, value=None, formula=None, weight="Light", w=W, h=H):
    t = mk(comp, "textTOP", name, x, y)
    setp(t, font=FONT, typeface=weight, fontsizexunit="pixels", fontsizex=size, alignx=align, aligny="top", positionx=left,
         positiony=-top, linespacing=6, bgalpha=0, outputresolution="custom", resolutionw=w, resolutionh=h)
    if formula:
        expr(t, text=formula)
    else:
        setp(t, text=value)
    return t


def words(comp, heads):
    info = mk(comp, "poptoCHOP", "twin_info", 5, 12)                    # one point, read a frame late: no waiting on the GPU
    setp(info, pop=heads.path, downloadtype="nextframe", attribscope="Info", thinoutrange=True, thinrangestart=0, thinrangelength=1)
    gap, age = "op('twin_info')[0]", "op('twin_info')[1]"
    names = text(comp, "param_names", 6, 13, 16, "left", 30, 88, "\u03c1\n\u03c3\n\u03b2\ndt\nregime")
    values = text(comp, "param_values", 6, 14, 16, "left", 100, 88, formula=(
        f"f\"{{op('rho')[0].eval():.2f}}\\n{SIGMA:g}\\n{BETA:.3f}\\n{DT:g}\\n{{'chaotic' if op('rho')[0] > {RHO_CHAOS} else 'stable spiral'}}\""))
    readouts = text(comp, "readouts", 6, 15, 16, "right", -30, 88, weight="Regular", formula=(
        "'+ MOVE_HAND: ' + ('HOLDING' if op('hands_in')['move_holding'] else 'NONE') + "
        "f\"\\n+ ZOOM: x{op('hands_in')['move_zoom'].eval():.2f}\" + "
        "'\\n+ CONTROL_HAND: ' + ('ACTIVE' if op('hands_in')['control_active'] else 'NONE') + "
        f"f\"\\n+ TIME_SPEED: x{{op('speed')[0].eval():.2f}}\" + "
        f"(f\"\\n+ \u0394: {{{gap}.eval():.3f}}\" if {age} < {TWIN_LIFE} else '\\n+ \u0394: PINCH FOR TWIN')"))
    title = text(comp, "title", 6, 12, 34, "left", 28, 30, "Lorenz Attractor")
    stack = mk(comp, "compositeTOP", "words", 7, 13)
    setp(stack, operand="add", outputresolution="custom", resolutionw=W, resolutionh=H)
    for i, t in enumerate((title, names, values, readouts)):
        wire(t, stack, i)
    sheet = mk(comp, "textTOP", "tick_sheet", 6, 16)
    rows = mk(comp, "tableDAT", "tick_rows", 5, 16)
    rows.clear()
    rows.appendRow(["x", "y", "text"])
    labels = tick_labels()
    for i, row in enumerate(labels):
        rows.appendRow([LABEL_W / 2, (len(labels) - 1 - i + 0.5) * LABEL_H, row[0]])
    setp(sheet, specdat=rows.path, text="", font=FONT, typeface="Regular", fontsizexunit="pixels", fontsizex=13, alignx="center",
         aligny="center", bgalpha=0, outputresolution="custom", resolutionw=LABEL_W, resolutionh=LABEL_H * len(labels))
    tag = text(comp, "twin_label", 6, 17, 14, "center", 0, 4, weight="Regular", w=120, h=24,
               formula=f"f\"\u0394 {{{gap}.eval():.3f}}\"")
    return stack, sheet, tag


def picture(comp, render, stack, sheet, tag):
    glow = mk(comp, "bloomTOP", "bloom", 7, 5)
    setp(glow, preblacklevel=0.1, minbloomradius=0.1, maxbloomradius=0.5, bloomthreshold=0.3, bloomfill=0.4, bloomintensity=0.35,
         format="rgba16float")
    wire(render, glow)
    if td.op(VIDEO) is not None:
        cam = mk(comp, "selectTOP", "webcam", 7, 8)
        setp(cam, top=VIDEO)
    else:
        cam = mk(comp, "constantTOP", "webcam", 7, 8)
        setp(cam, colorr=0, colorg=0, colorb=0)
    grade = mk(comp, "glslmultiTOP", "grade", 8, 5)
    setp(grade, pixeldat=text_dat(comp, "grade_code", shader("grade"), 8, 6).path, format="rgba8fixed", outputresolution="custom",
         resolutionw=W, resolutionh=H)
    shown = f"min(max(({TWIN_LIFE} - op('twin_info')[1]) / 2, 0), 1)"
    uniforms(grade, {**POSE, "uMix": ["parent().par.Webcam", "op('twin_info')[2]", "op('twin_info')[3]", shown]})
    for i, t in enumerate((glow, cam, stack, sheet, tag)):
        wire(t, grade, i)
    return grade


def build(viewer=True):
    ensure_root()
    comp = container("cvs_attractor")
    comp.nodeX, comp.nodeY = 440, -200
    brightness = comp.appendCustomPage("Attractor").appendFloat("Webcam", label="Webcam")[0]
    brightness.default = brightness.val = 0.42
    hand_input(comp)
    controls(comp)
    render, heads = draw(comp, simulate(comp))
    return finish(comp, picture(comp, render, *words(comp, heads)), "attractor", 9, 5, viewer=viewer)


if __name__ in ("__main__", "<run_path>"):
    build()
