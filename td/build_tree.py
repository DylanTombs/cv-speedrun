"""TouchDesigner: GPU particle Christmas tree, pushed around by your hands. In the Textport:
    import runpy; runpy.run_path('/Users/dylantombs/cv-speedrun/td/build_tree.py')
Reads /project1/cvs_hands/out (mouse stand-in if that isn't built). Custom parameters on /project1/cvs_tree:
    Record   on = record your hands (and the webcam), off = save the take to cache/recordings/
    Render   play the take back frame by frame at Render Points and write cache/recordings/tree.mov
    Source   live hands or the recorded take;  Webcam = how much camera shows behind the tree
Right fingertip pushes and swirls the points, right pinch bursts them, an open right hand also moves, zooms and
twists the tree. Left spread builds it, left pinch sends light up it. With no hands it stands lit, snow falling.

Started from Derivative's OP Snippets: pointgeneratorPOP (points), feedbackPOP (the loop), glslPOP (per-point
maths), forceradialPOP (radial + swirl force). Python only builds the network and handles button presses.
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

SHADERS = os.path.join(HERE, "tree")
TAKES = os.path.join(REPO, "cache", "recordings")
VIDEO = "/project1/MediaPipe/video"
LIVE_POINTS, RENDER_POINTS = 200_000, 900_000
MAX_POINTS = 2_000_000
EYE = 24.0                                   # camera distance, same as common.glsl
EXPOSURE, REFERENCE_POINTS = 0.48, 200_000   # brightness is shared out, so more points means finer, not brighter
POINT_PIXELS = 2.3
FPS = 60
NEEDED = ["hand_count", "td_x", "td_y", "move_zoom", "td_rx", "td_ry", "td_rz", "control_active", "control_spread",
          "control_pinch", "control_taps"] + [f"cursor_{s}_{k}" for s in "rl" for k in ("tx", "ty", "speed", "active", "down")]

BUTTONS = '''# Parameter Execute: the Record switch and the Render button (events only, nothing per frame).
import os
TAKES = "__TAKES__"
TAKE = os.path.join(TAKES, "hands.bclip")

def onValueChange(par, prev):
    if par.name != "Record":
        return
    recorder = op("recorder")
    camera = op("webcam_movie")
    if camera:
        camera.par.record = bool(par.eval())
    if par.eval():
        recorder.par.resetpulse.pulse()
        return
    os.makedirs(TAKES, exist_ok=True)
    recorder.save(TAKE)
    op("take").par.file = TAKE
    op("take").par.refreshpulse.pulse()
    if op("webcam_take"):
        op("webcam_take").par.reloadpulse.pulse()
    print(f"saved {recorder.numSamples} frames of hands to {TAKE}")

def onPulse(par):
    if par.name != "Render":
        return
    if not os.path.exists(TAKE):
        print("Nothing recorded yet: switch Record on, move your hands, switch it off, then press Render.")
        return
    start_render()

def start_render():
    comp = parent()
    comp.store("before", (comp.par.Source.eval(), comp.par.Points.eval(), project.realTime))
    op("take").par.file = TAKE
    comp.par.Source, comp.par.Points = "take", comp.par.Renderpoints.eval()
    project.realTime = False                     # every frame is finished before the next one starts
    op("loop").par.initializepulse.pulse()
    op("play_head").par.resetpulse.pulse()
    op("movie").par.record = True

def stop_render():
    comp = parent()
    op("movie").par.record = False
    source, points, real_time = comp.fetch("before", ("live", comp.par.Points.eval(), True))
    comp.par.Source, comp.par.Points, project.realTime = source, points, real_time
    print(f"rendered {op('movie').par.file.eval()}")
'''
END_OF_TAKE = '''def onOffToOn(channel, sampleIndex, val, prev):
    if op("movie").par.record.eval():
        op("buttons").module.stop_render()
'''


def shader(name, uses_common=True):
    parts = (["common.glsl"] if uses_common else []) + [f"{name}.glsl"]
    return "\n".join(open(os.path.join(SHADERS, p)).read() for p in parts)


def controls(comp):
    page = comp.appendCustomPage("Tree")
    points = page.appendInt("Points", label="Points")[0]
    render_points = page.appendInt("Renderpoints", label="Render Points")[0]
    for p, v in ((points, LIVE_POINTS), (render_points, RENDER_POINTS)):
        p.min, p.max, p.clampMin, p.clampMax, p.normMin, p.normMax = 1000, MAX_POINTS, True, True, 1000, MAX_POINTS
        p.default = p.val = v
    source = page.appendMenu("Source", label="Hands From")[0]
    source.menuNames, source.menuLabels = ["live", "take"], ["Live", "Recorded Take"]
    page.appendToggle("Record", label="Record Hands")
    page.appendPulse("Render", label="Render Take")
    page.appendFloat("Webcam", label="Webcam")[0].val = 0


def hand_input(comp):
    """hands_in = the only place that knows where hands come from."""
    live_hands = td.op(f"{HANDS}/out") is not None
    stand_in = mk(comp, "constantCHOP", "stand_in", -2, 1)
    stand_in.seq.const.numBlocks = len(NEEDED)
    for i, name in enumerate(NEEDED):
        setp(stand_in, **{f"const{i}name": name, f"const{i}value": {"move_zoom": 1, "control_spread": 0.6}.get(name, 0)})
    if not live_hands:
        mouse = mk(comp, "mouseinCHOP", "mouse", -2, 2)
        setp(mouse, output="normal", posxname="x", posyname="y", lbuttonname="left", rbuttonname="right")
        at = {n: i for i, n in enumerate(NEEDED)}
        half_w, half_h = ORTHO_W / 2, ORTHO_W / 2 * H / W
        for name, e in (("cursor_r_tx", f"op('mouse')['x'] * {half_w}"), ("cursor_r_ty", f"op('mouse')['y'] * {half_h}"),
                        ("cursor_r_active", "1"), ("cursor_r_down", "op('mouse')['left']"), ("control_taps", "op('mouse_taps')[0]")):
            expr(stand_in, **{f"const{at[name]}value": e})
        taps = mk(comp, "countCHOP", "mouse_taps", -1, 2)
        right = mk(comp, "selectCHOP", "mouse_right", -2, 3)
        setp(right, chops=mouse.path, channames="right")
        setp(taps, threshup=0.5, threshdown=0.5)
        wire(right, taps)
        issues.append("no cvs_hands yet: using the mouse (move = push, left = burst, right = light up). Rebuild after hands.")
    live = mk(comp, "selectCHOP", "hands_in", -1, 0)
    setp(live, chops=f"{HANDS}/out" if live_hands else stand_in.path, channames=" ".join(NEEDED))
    recorder = mk(comp, "trailCHOP", "recorder", 0, 2)       # grows with the take (Record CHOP is tied to the looping timeline)
    setp(recorder, active=False, growlength=True, capture="timeslice")
    wire(live, recorder)
    return live, recorder


def playback(comp, live, recorder):
    """The recorded take, read one frame per rendered frame, so the render matches your movement exactly."""
    expr(recorder, active="parent().par.Record")
    keep = mk(comp, "chopexecuteDAT", "keep_recording", 1, 2)       # no callbacks: watching it makes it cook every frame
    setp(keep, chop=recorder.path)
    take = mk(comp, "fileinCHOP", "take", -1, 4)
    saved = os.path.join(TAKES, "hands.bclip")
    setp(take, file=saved if os.path.exists(saved) else "", rateoption="nochange", rate=FPS)
    head = mk(comp, "speedCHOP", "play_head", -1, 5)
    rate = mk(comp, "constantCHOP", "frames_per_second", -2, 5)
    setp(rate, const0name="frame")
    expr(rate, const0value=f"{FPS} if parent().par.Source == 'take' else 0")
    wire(rate, head)
    now = mk(comp, "trimCHOP", "take_now", 0, 4)
    setp(now, relative="abs", startunit="samples", endunit="samples")
    frame = "op('take').start + min(int(op('play_head')[0]), max(op('take').numSamples - 1, 0))"   # takes keep their start
    expr(now, start=frame, end=frame)
    wire(take, now)
    end = mk(comp, "constantCHOP", "take_over", 0, 6)
    setp(end, const0name="over")
    expr(end, const0value="op('play_head')[0] >= op('take').numSamples")
    watcher = mk(comp, "chopexecuteDAT", "take_end", 1, 6)
    watcher.text = END_OF_TAKE
    setp(watcher, chop=end.path, offtoon=True, valuechange=False)
    pick = mk(comp, "switchCHOP", "hands", 1, 1)
    wire(live, pick, 0)
    wire(now, pick, 1)
    expr(pick, index="1 if parent().par.Source == 'take' and op('take').numChans else 0")
    return pick


def story(comp, hands):
    """Slow values driven by the hands: how built the tree is, and the time since the last left pinch."""
    target = mk(comp, "constantCHOP", "build_target", 2, 1)
    setp(target, const0name="build")
    expr(target, const0value="min(max(op('hands')['control_spread'] * 3 - 0.05, 0), 1) if op('hands')['control_active'] else 1")
    build = mk(comp, "lagCHOP", "build", 3, 1)
    setp(build, lag1=0.45, lag2=1.2)                          # grows quickly, shrinks slowly
    pinch = mk(comp, "selectCHOP", "pinching", 2, 4)
    setp(pinch, chops=hands.path, channames="control_pinch")
    steady = mk(comp, "holdCHOP", "build_held", 3, 3)        # pinching closes the fingers: don't let that shrink the tree
    setp(steady, sample="whileoff")
    wire(target, steady, 0)
    wire(pinch, steady, 1)
    wire(steady, build)
    taps = mk(comp, "selectCHOP", "taps", 2, 2)
    setp(taps, chops=hands.path, channames="control_taps")
    tapped = mk(comp, "slopeCHOP", "tapped", 3, 2)
    wire(taps, tapped)
    one = mk(comp, "constantCHOP", "one", 2, 3)
    setp(one, const0name="since", const0value=1)
    since = mk(comp, "speedCHOP", "since_tap", 4, 2)         # seconds since the pinch; starts with one wave
    setp(since, limittype="clamp", min=0, max=30)
    wire(one, since, 0)
    wire(tapped, since, 1)
    zoomed = mk(comp, "filterCHOP", "hands_smooth", 2, 0)    # a light touch, so tracking noise never shows in the tree
    setp(zoomed, type="gauss", width=1, widthunit="frames")
    wire(hands, zoomed)


HAND = "op('hands')['{}']"
UNIFORMS = {
    "uClock": ["absTime.frame / %d" % FPS, "op('build')[0]", str(1 / FPS), "0"],
    "uPose": [HAND.format(c) for c in ("td_x", "td_y", "move_zoom")],
    "uRot": [HAND.format("td_rx"), HAND.format("td_ry") + f" + absTime.frame / {FPS} * 7", HAND.format("td_rz"), "0"],
    "uRight": [HAND.format(f"cursor_r_{c}") for c in ("tx", "ty", "speed", "active")],
    "uLeft": [HAND.format(f"cursor_l_{c}") for c in ("tx", "ty", "speed", "active")],
    "uDown": [HAND.format("cursor_r_down"), HAND.format("cursor_l_down"), "op('since_tap')[0]",
              f"{REFERENCE_POINTS} / parent().par.Points"],
}
UNIFORMS["uPose"] = [UNIFORMS["uPose"][0], UNIFORMS["uPose"][1], "0", UNIFORMS["uPose"][2]]


def uniforms(o, values, vec4=True):
    o.seq.vec.numBlocks = len(values)
    for i, (name, parts) in enumerate(values.items()):
        setp(o, **{f"vec{i}name": name})
        if vec4 and hasattr(o.par, f"vec{i}type"):
            setp(o, **{f"vec{i}type": "vec4"})
        expr(o, **{f"vec{i}value{a}": e for a, e in zip("xyzw", parts)})


def glsl_pop(comp, name, source, outputs, created, x, y, values=None):
    g = mk(comp, "glslPOP", name, x, y)
    setp(g, computedat=text_dat(comp, f"{name}_code", shader(name), x, y + 1).path, outputattrs=outputs)
    g.seq.attr.numBlocks = max(len(created), 1)
    for i, (attr, size) in enumerate(created.items()):
        known = {"Color": "color", "PointScale": "pointscale"}.get(attr)
        setp(g, **{f"attr{i}name": known or "custom"})
        if known is None:
            setp(g, **{f"attr{i}customname": attr, f"attr{i}type": "float", f"attr{i}numcomps": str(size)})
    if values:
        uniforms(g, values)
    wire(source, g)
    return g


def particles(comp):
    points = mk(comp, "pointgeneratorPOP", "points", 0, 9)
    setp(points, shape="box", normal="none")
    expr(points, numpoints="parent().par.Points")
    rest = glsl_pop(comp, "rest", points, "P Tint Info Off Vel", {"Tint": 4, "Info": 4, "Off": 3, "Vel": 3}, 1, 9)
    loop = mk(comp, "feedbackPOP", "loop", 2, 9)
    wire(rest, loop)
    sim = glsl_pop(comp, "sim", loop, "Off Vel", {}, 3, 9, UNIFORMS)
    setp(loop, targetpop=sim.path)
    shade = glsl_pop(comp, "shade", sim, "P Color PointScale", {"Color": 4, "PointScale": 1}, 4, 9, UNIFORMS)
    return shade


def draw(comp, points):
    dot = mk(comp, "glslTOP", "soft_dot", 4, 12)
    setp(dot, pixeldat=text_dat(comp, "soft_dot_code", shader("dot", uses_common=False), 4, 13).path, format="rgba16float",
         outputresolution="custom", resolutionw=64, resolutionh=64)
    mat = mk(comp, "pointspriteMAT", "glow", 5, 11)
    setp(mat, colormap=dot.path, pointsize=POINT_PIXELS, sizingmodel="constatten", attenpscale=0, blending=True,
         srcblend="one", destblend="one", depthtest=False, depthwriting=False)
    geo = mk(comp, "geometryCOMP", "tree_geo", 5, 9)
    for c in list(geo.children):
        c.destroy()
    inside = mk(geo, "selectPOP", "points", 0, 0)
    setp(inside, pop=points.path)
    inside.render = inside.display = True
    setp(geo, material=mat.path)
    cam = mk(comp, "cameraCOMP", "cam", 5, 10)
    setp(cam, tz=EYE, fov=2 * math.degrees(math.atan(ORTHO_W / 2 / EYE)), far=100)
    render = mk(comp, "renderTOP", "render", 6, 9)
    setp(render, camera=cam.path, geometry=geo.path, outputresolution="custom", resolutionw=W, resolutionh=H, bgcolora=0,
         antialias="aa1", format="rgba16float")
    return render


def webcam_take(comp, live):
    """Record also films the webcam, so a render shows the footage that matches the recorded hands."""
    film = os.path.join(TAKES, "webcam.mov")
    out = mk(comp, "moviefileoutTOP", "webcam_movie", 8, 12)
    setp(out, type="movie", videocodec="mjpa", file=film, fps=FPS, record=False)
    wire(live, out)
    footage = mk(comp, "moviefileinTOP", "webcam_take", 7, 12)
    setp(footage, file=film, playmode="specify", indexunit="indices")
    expr(footage, index="int(op('play_head')[0])")
    pick = mk(comp, "switchTOP", "webcam_pick", 8, 11)
    wire(live, pick, 0)
    wire(footage, pick, 1)
    expr(pick, index="1 if parent().par.Source == 'take' else 0")
    return pick


def finish_picture(comp, render):
    glow = mk(comp, "bloomTOP", "bloom", 7, 9)
    setp(glow, preblacklevel=0.12, minbloomradius=0.15, maxbloomradius=0.75, bloomthreshold=0.25, bloomfill=0.5,
         bloomintensity=0.55, format="rgba16float")
    wire(render, glow)
    cam = mk(comp, "selectTOP", "webcam", 7, 11)
    if td.op(VIDEO) is not None:
        setp(cam, top=VIDEO)
        cam = webcam_take(comp, cam)
    else:
        cam.destroy()
        cam = mk(comp, "constantTOP", "webcam", 7, 11)
        setp(cam, colorr=0, colorg=0, colorb=0)
    grade = mk(comp, "glslTOP", "grade", 8, 9)
    setp(grade, pixeldat=text_dat(comp, "grade_code", shader("grade", uses_common=False), 8, 10).path, format="rgba8fixed",
         outputresolution="custom", resolutionw=W, resolutionh=H)
    uniforms(grade, {"uMix": ["parent().par.Webcam", str(EXPOSURE), f"0.5 + op('hands')['td_x'] / {ORTHO_W}",
                              f"0.5 + op('hands')['td_y'] / {ORTHO_W * H / W}"]})
    wire(glow, grade, 0)
    wire(cam, grade, 1)
    return grade


def movie(comp, out):
    os.makedirs(TAKES, exist_ok=True)
    m = mk(comp, "moviefileoutTOP", "movie", 10, 9)
    setp(m, type="movie", videocodec="prores", file=os.path.join(TAKES, "tree.mov"), fps=FPS, record=False)
    wire(out, m)


def build(viewer=True):
    ensure_root()
    comp = container("cvs_tree")
    comp.nodeX, comp.nodeY = 440, 0
    controls(comp)
    live, recorder = hand_input(comp)
    hands = playback(comp, live, recorder)
    story(comp, hands)
    picture = finish_picture(comp, draw(comp, particles(comp)))
    buttons = mk(comp, "parameterexecuteDAT", "buttons", 1, 5)
    buttons.text = BUTTONS.replace("__TAKES__", TAKES)
    setp(buttons, op=comp.path, pars="Record Render", valuechange=True, onpulse=True, custom=True, builtin=False)
    out = finish(comp, picture, "tree", 9, 9, viewer=viewer)
    movie(comp, out)
    return out


if __name__ in ("__main__", "<run_path>"):
    build()
