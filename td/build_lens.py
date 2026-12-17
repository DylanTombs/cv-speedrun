"""TouchDesigner: the hand lens, a window between your hands that shows the room through an effect. In the Textport:
    import runpy; runpy.run_path('/Users/dylantombs/cv-speedrun/td/build_lens.py')
Reads /project1/cvs_hands/out: both index fingertips and thumbs are the corners. The E key cycles acid, dither, glitch
and neon (the lens_effect channel in /project1/cvs_lens/effect). Webcam = how bright the room is outside the window.

Started from the earlier lens shader in this repo. Python only builds the network and handles the E key.
"""
import importlib
import os
import sys

import td

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tdkit  # noqa: E402

importlib.reload(tdkit)
from tdkit import H, HANDS, W, container, ensure_root, expr, finish, issues, mk, setp, text_dat, wire  # noqa: E402

SHADERS = os.path.join(HERE, "lens")
VIDEO = "/project1/MediaPipe/video"
EFFECTS = ("acid", "dither", "glitch", "neon")
CORNERS = [f"lens_c{i}{a}" for i in range(4) for a in "xy"]
CORNERS_IDLE = (0.35, 0.35, 0.65, 0.35, 0.65, 0.65, 0.35, 0.65)
OPEN_TIME, CLOSE_TIME = 0.16, 0.14            # seconds
ROOM = 0.55                                   # webcam brightness outside the window
FONT = "Helvetica"

NEXT_EFFECT = '''# Keyboard In callbacks: E shows the next effect.
def onKey(dat, key, character, alt, lAlt, rAlt, ctrl, lCtrl, rCtrl, shift, lShift, rShift, state, time, cmd, lCmd, rCmd):
    if state and key == "e" and not (ctrl or cmd or alt):
        effect = op("effect").par.const0value
        effect.val = (int(effect.eval()) + 1) % __COUNT__
'''


def shader(name):
    return "\n".join(open(os.path.join(SHADERS, f"{part}.glsl")).read() for part in ("common", name))


# ---------------------------------------------------------------- inputs

def hand_input(comp):
    """window = the corners (kept while closing, so it shrinks where it was); open = 0..1, eased."""
    source = f"{HANDS}/out"
    if td.op(source) is None:
        idle = mk(comp, "constantCHOP", "no_hands", -2, 0)
        values = {"lens_active": 0, **dict(zip(CORNERS, CORNERS_IDLE))}
        idle.seq.const.numBlocks = len(values)
        for i, (name, value) in enumerate(values.items()):
            setp(idle, **{f"const{i}name": name, f"const{i}value": value})
        source = idle.path
        issues.append("no /project1/cvs_hands: run td/build_hands.py first, then rebuild this")
    hands = mk(comp, "selectCHOP", "hands_in", -1, 0)
    setp(hands, chops=source, channames=" ".join(["lens_active", *CORNERS]))
    parts = {}
    for row, (name, channels) in enumerate((("active", "lens_active"), ("corners", "lens_c*"))):
        parts[name] = mk(comp, "selectCHOP", name, 0, row)
        setp(parts[name], chops=hands.path, channames=channels)
    keep = mk(comp, "holdCHOP", "window", 1, 1)
    setp(keep, sample="whileon")
    wire(parts["corners"], keep, 0)
    wire(parts["active"], keep, 1)
    opened = mk(comp, "lagCHOP", "open", 1, 0)
    setp(opened, lag1=OPEN_TIME, lag2=CLOSE_TIME)
    wire(parts["active"], opened)


def effect_input(comp):
    effect = mk(comp, "constantCHOP", "effect", 0, 3)
    setp(effect, const0name="lens_effect", const0value=0)
    names = mk(comp, "tableDAT", "effect_names", 0, 4)
    names.clear()
    for name in EFFECTS:
        names.appendRow([name])
    callbacks = text_dat(comp, "next_effect", NEXT_EFFECT.replace("__COUNT__", str(len(EFFECTS))), 1, 4)
    setp(mk(comp, "keyboardinDAT", "keys", 1, 3), keys="e", callbacks=callbacks.path)


def webcam(comp):
    if td.op(VIDEO) is not None:
        cam = mk(comp, "selectTOP", "webcam", 0, 6)
        setp(cam, top=VIDEO)
        return cam
    cam = mk(comp, "moviefileinTOP", "webcam", 0, 6)            # no plugin: a still picture to test with
    setp(cam, file=os.path.join(td.app.samplesFolder, "Map", "Banana.tif"))
    fit = mk(comp, "fitTOP", "webcam_fit", 1, 6)
    setp(fit, fit="fill", outputresolution="custom", resolutionw=W, resolutionh=H)
    wire(cam, fit)
    return fit


# ---------------------------------------------------------------- picture

CORNER = "op('window')['{}']"
UNIFORMS = {"uC01": [CORNER.format(c) for c in CORNERS[:4]], "uC23": [CORNER.format(c) for c in CORNERS[4:]],
            "uState": ["op('open')[0]", "op('effect')['lens_effect']", "absTime.seconds", "parent().par.Webcam"]}


def glsl(comp, name, inputs, x, y, pixel_format):
    g = mk(comp, "glslmultiTOP", name, x, y)
    setp(g, pixeldat=text_dat(comp, f"{name}_code", shader(name), x, y + 1).path, format=pixel_format, outputresolution="custom",
         resolutionw=W, resolutionh=H, inputextenduv="mirror")
    g.seq.vec.numBlocks = len(UNIFORMS)
    for i, (uniform, parts) in enumerate(UNIFORMS.items()):
        setp(g, **{f"vec{i}name": uniform})
        expr(g, **{f"vec{i}value{a}": e for a, e in zip("xyzw", parts)})
    for i, source in enumerate(inputs):
        wire(source, g, i)
    return g


def blur(comp, name, source, size, x, y, shrink=1):
    b = mk(comp, "blurTOP", name, x, y)
    setp(b, size=size, outputresolution="custom", resolutionw=W // shrink, resolutionh=H // shrink, extend="hold")
    wire(source, b)
    return b


def text(comp, name, x, y, size, align, left, top, value=None, formula=None, weight="Light", w=W, h=H):
    t = mk(comp, "textTOP", name, x, y)
    setp(t, font=FONT, typeface=weight, fontsizexunit="pixels", fontsizex=size, alignx=align, aligny="top", positionx=left,
         positiony=-top, linespacing=6, bgalpha=0, outputresolution="custom", resolutionw=w, resolutionh=h)
    if formula:
        expr(t, text=formula)
    else:
        setp(t, text=value)
    return t


def words(comp):
    c = [f"op('window')['{name}'].eval()" for name in CORNERS]
    xs, ys = ", ".join(c[0::2]), ", ".join(c[1::2])
    name = "op('effect_names')[int(op('effect')['lens_effect']), 0].val"
    shown = "op('active')[0] > 0.5"
    title = text(comp, "title", 3, 9, 34, "left", 28, 30, "Hand Lens")
    labels = text(comp, "param_names", 3, 10, 16, "left", 30, 88, "effect\nnext")
    values = text(comp, "param_values", 3, 11, 16, "left", 100, 88, formula=f"{name} + '\\nE'")
    readouts = text(comp, "readouts", 3, 12, 16, "right", -30, 88, weight="Regular", formula=(
        f"('+ WINDOW: OPEN\\n+ WIDTH: ' + str(int((max({xs}) - min({xs})) * {W})) + ' px\\n+ HEIGHT: ' + "
        f"str(int((max({ys}) - min({ys})) * {H})) + ' px') if {shown} else '+ WINDOW: FRAME IT WITH BOTH HANDS'"))
    stack = mk(comp, "compositeTOP", "words", 4, 10)
    setp(stack, operand="add", outputresolution="custom", resolutionw=W, resolutionh=H)
    for i, t in enumerate((title, labels, values, readouts)):
        wire(t, stack, i)
    return stack, text(comp, "effect_tag", 3, 13, 15, "center", 0, 4, weight="Regular", w=160, h=24, formula=f"{name}.upper()")


def build(viewer=True):
    ensure_root()
    comp = container("cvs_lens")
    comp.nodeX, comp.nodeY = 440, -400
    room = comp.appendCustomPage("Lens").appendFloat("Webcam", label="Webcam")[0]
    room.default = room.val = ROOM
    hand_input(comp)
    effect_input(comp)
    cam = webcam(comp)
    effects = glsl(comp, "effects", [cam, blur(comp, "soft", cam, 5, 2, 7), blur(comp, "around", cam, 30, 2, 8, shrink=4)],
                   3, 6, "rgba16float")
    glow = blur(comp, "glow", effects, 14, 4, 7, shrink=4)
    frame = glsl(comp, "frame", [cam, effects, glow, *words(comp)], 5, 6, "rgba8fixed")
    return finish(comp, frame, "lens", 6, 6, viewer=viewer)


if __name__ in ("__main__", "<run_path>"):
    build()
