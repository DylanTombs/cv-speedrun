"""Shared helpers for the TouchDesigner build scripts (runs inside TouchDesigner's Python).

Every build is defensive: an operator type or parameter that doesn't exist in this TouchDesigner
version is logged instead of crashing, and the log is printed + kept in a 'build_report' DAT so the
network can be fixed quickly. Rebuilding replaces the previous container of the same name.
"""
import os

import td

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = "/project1"
HANDS = f"{ROOT}/cvs_hands"
SHOW = f"{ROOT}/cvs_show"           # switcher; its state CHOP holds the selected effect + lens effect
OSC_PORT = 7000
W, H = 1280, 720
ORTHO_W = 16.0                      # scene units across the frame; height = 9
issues = []


def _type(name):
    return getattr(td, name, None) or name


def mk(parent, typ, name, x=0, y=0):
    try:
        o = parent.create(_type(typ), name)
    except Exception as err:
        issues.append(f"could not create {typ} '{name}': {err}")
        raise
    o.nodeX, o.nodeY = int(x * 220), int(-y * 160)
    return o


def setp(o, **kw):
    for k, v in kw.items():
        p = getattr(o.par, k, None)
        if p is None:
            issues.append(f"{o.path}: no parameter '{k}'")
            continue
        try:
            p.val = v
        except Exception as err:
            issues.append(f"{o.path}.{k} = {v!r}: {err}")


def expr(o, **kw):
    for k, v in kw.items():
        p = getattr(o.par, k, None)
        if p is None:
            issues.append(f"{o.path}: no parameter '{k}' (expression {v})")
            continue
        try:
            p.expr = v
            p.mode = type(p.mode).EXPRESSION  # ParMode isn't exposed on the td module in every build
        except Exception as err:
            issues.append(f"{o.path}.{k} expr {v!r}: {err}")


def wire(src, dst, index=0):
    try:
        dst.inputConnectors[index].connect(src)
    except Exception as err:
        issues.append(f"wire {src.path} -> {dst.path}[{index}]: {err}")


def text_dat(parent, name, text, x=0, y=0):
    d = mk(parent, "textDAT", name, x, y)
    d.text = text
    return d


def container(name):
    root = td.op(ROOT)
    old = root.op(name)
    if old is not None:
        old.destroy()
    issues.clear()
    return mk(root, "baseCOMP", name, 2, 0)


# ---------------------------------------------------------------- hands (shared OSC adapter)

ADAPTER = '''
DEFAULTS = {
    "move_holding": 0, "move_x": 0.5, "move_y": 0.5, "move_zoom": 1.0,
    "move_rx": 0.0, "move_ry": 0.0, "move_rz": 0.0, "move_spin": 0.0,
    "control_active": 0, "control_spread": 0.6, "control_dial": 0.0,
    "control_pinch": 0, "control_tap": 0, "control_taps": 0, "hand_count": 0,
    "lens_active": 0, "lens_effect": 0, "show_index": 0,
}
for i in range(4):
    DEFAULTS["lens_c%dx" % i] = 0.5
    DEFAULTS["lens_c%dy" % i] = 0.5

def onCook(scriptOp):
    vals = dict(DEFAULTS)
    if scriptOp.inputs:
        for c in scriptOp.inputs[0].chans():
            vals[c.name.strip("/").replace("/", "_")] = c.eval()
    # TouchDesigner is y-up / z-toward-camera: flip y and z rotation from the tracker's screen frame
    vals["td_rx"], vals["td_ry"], vals["td_rz"] = vals["move_rx"], -vals["move_ry"], -vals["move_rz"]
    vals["td_x"] = (vals["move_x"] - 0.5) * __W__
    vals["td_y"] = (0.5 - vals["move_y"]) * __H__
    scriptOp.clear()
    for k, v in vals.items():
        scriptOp.appendChan(k)[0] = v
'''.replace("__W__", str(ORTHO_W)).replace("__H__", str(ORTHO_W * H / W))


def hands():
    """The shared /project1/cvs_hands: OSC In (port 7000) -> clean channels in .../cvs_hands/out."""
    root = td.op(ROOT)
    comp = root.op("cvs_hands")
    if comp is not None:
        cb = comp.op("adapter_callbacks")
        if cb is not None and cb.text != ADAPTER:
            cb.text = ADAPTER  # pick up new channels after an update
        return comp.op("out")
    comp = mk(root, "baseCOMP", "cvs_hands", 0, 0)
    osc = mk(comp, "oscinCHOP", "osc", 0, 0)
    setp(osc, port=OSC_PORT)
    cb = text_dat(comp, "adapter_callbacks", ADAPTER, 1, 1)
    adapter = mk(comp, "scriptCHOP", "adapter", 1, 0)
    setp(adapter, callbacks=cb.path)
    wire(osc, adapter)
    out = mk(comp, "nullCHOP", "out", 2, 0)
    wire(adapter, out)
    return out


def state(name):
    """Expression reading the switcher state (set by keys 1-4 / E inside TouchDesigner)."""
    return f"(op('{SHOW}/state')['{name}'] if op('{SHOW}/state') is not None else 0)"


def ch(name):
    """Expression reading a hands channel, e.g. ch('move_zoom')."""
    return f"op('{HANDS}/out')['{name}']"


# ---------------------------------------------------------------- 3D + render helpers

def every_frame(parent, targets, x=0, y=3, show_index=None):
    """Execute DAT that force-cooks the given operators each frame (for time-based Script CHOPs).
    With show_index, only while that effect is the one selected in the switcher (keys 1-4)."""
    guard = ""
    if show_index is not None:
        guard = (f"    s = op('{SHOW}/state')\n"
                 f"    if s is not None and s['index'] is not None and int(s['index'].eval()) != {show_index}:\n"
                 f"        return\n")
    code = "def onFrameStart(frame):\n" + guard + "".join(f"    op('{t.path}').cook(force=True)\n" for t in targets)
    ex = mk(parent, "executeDAT", "tick", x, y)
    ex.text = code
    setp(ex, framestart=True, active=True)
    return ex


def dot_geo(parent, name, chop, radius, mat, x=0, y=0):
    """Geometry COMP instancing a tiny sphere once per sample of `chop` (tx ty tz, r g b a, sx sy sz)."""
    geo = mk(parent, "geometryCOMP", name, x, y)
    for c in list(geo.children):
        c.destroy()
    s = mk(geo, "sphereSOP", "dot", 0, 0)
    setp(s, radx=radius, rady=radius, radz=radius, rows=5, cols=7)
    s.render = s.display = True
    setp(geo, instancing=True, instanceop=chop.path, instancetx="tx", instancety="ty", instancetz="tz",
         instancesx="sx", instancesy="sy", instancesz="sz",
         instancer="r", instanceg="g", instanceb="b", instancea="a", material=mat.path)
    return geo


def glow_mat(parent, name, x=0, y=0):
    """Additive, unlit material: overlapping dots add up into glow."""
    m = mk(parent, "constantMAT", name, x, y)
    setp(m, colorr=0.45, colorg=0.45, colorb=0.45, alpha=1, blending=True, srcblend="one", destblend="one",
         depthtest=False)
    return m


def ortho_camera(parent, x=0, y=0):
    cam = mk(parent, "cameraCOMP", "cam", x, y)
    setp(cam, projection="ortho", orthowidth=ORTHO_W, tz=20, far=100)
    return cam


def render(parent, geos, cam, x=0, y=0):
    r = mk(parent, "renderTOP", "render", x, y)
    setp(r, camera=cam.path, geometry=" ".join(g.path for g in geos), outputresolution="custom",
         resolutionw=W, resolutionh=H, bgcolora=0, antialias="aa8x")
    return r


def bloom(parent, src, x=0, y=0):
    """Bloom TOP if this version has it, else blur + add."""
    try:
        b = mk(parent, "bloomTOP", "bloom", x, y)
        wire(src, b)
        return b
    except Exception:
        issues.pop()  # bloomTOP missing is expected on older builds
    blur = mk(parent, "blurTOP", "glow_blur", x, y)
    setp(blur, size=24)
    wire(src, blur)
    add = mk(parent, "compositeTOP", "glow_add", x + 1, y)
    setp(add, operand="add")
    wire(src, add, 0)
    wire(blur, add, 1)
    return add


BUILTIN_CAMERA = ("facetime", "built-in", "builtin", "macbook")


def pick_builtin_camera(cam):
    """Choose the Mac's own camera, never an iPhone (Continuity Camera) that happens to be listed first."""
    p = getattr(cam.par, "device", None)
    if p is None:
        issues.append(f"{cam.path}: no 'device' parameter to pick the camera")
        return
    try:
        options = list(zip(p.menuNames, p.menuLabels))
    except Exception as err:
        issues.append(f"{cam.path}: could not list cameras: {err}")
        return
    for name, label in options:
        if any(k in label.lower() for k in BUILTIN_CAMERA):
            p.val = name
            return
    issues.append(f"{cam.path}: no built-in camera among {[label for _, label in options]}")


CAMERA = f"{ROOT}/cvs_camera"


def shared_camera():
    """One webcam for every effect (a camera device can only be opened by one Video Device In TOP)."""
    root = td.op(ROOT)
    comp = root.op("cvs_camera")
    if comp is not None and comp.op("out") is not None:
        return comp.op("out")
    if comp is not None:
        comp.destroy()
    comp = mk(root, "baseCOMP", "cvs_camera", 0, 2)
    cam = mk(comp, "videodeviceinTOP", "webcam", 0, 0)
    pick_builtin_camera(cam)
    flip = mk(comp, "flipTOP", "mirror", 1, 0)
    setp(flip, flipx=True)
    wire(cam, flip)
    out = mk(comp, "nullTOP", "out", 2, 0)
    wire(flip, out)
    return out


def camera_feed(parent, dim=0.6, x=0, y=0):
    """The shared webcam (mirrored like the tracker's preview), dimmed so the effect reads."""
    src = shared_camera()
    sel = mk(parent, "selectTOP", "webcam", x, y)
    setp(sel, top=src.path)
    lvl = mk(parent, "levelTOP", "dim", x + 2, y)
    setp(lvl, brightness1=dim)
    wire(sel, lvl)
    return lvl


def composite_add(parent, a, b, x=0, y=0, name="comp"):
    c = mk(parent, "compositeTOP", name, x, y)
    setp(c, operand="add", outputresolution="custom", resolutionw=W, resolutionh=H)
    wire(a, c, 0)
    wire(b, c, 1)
    return c


REPORT = os.path.join(REPO, "cache", "td_report.txt")


def dump(ops, title):
    """Append this build's issues + the real parameter names of key operators to cache/td_report.txt,
    so they can be read outside TouchDesigner."""
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "a") as f:
        f.write(f"===== {title} ({td.app.build if hasattr(td, 'app') else '?'})\n")
        f.write("issues:\n" + ("\n".join("  " + i for i in issues) or "  none") + "\n")
        for o in ops:
            try:
                names = sorted(p.name for p in o.pars())
                f.write(f"{o.OPType} {o.path}: {' '.join(names)}\n")
            except Exception as err:
                f.write(f"{o}: could not list pars: {err}\n")


def finish(parent, last, title, x=0, y=0, viewer=True):
    out = mk(parent, "nullTOP", "OUT", x, y)
    wire(last, out)
    report = "\n".join(issues) if issues else "no issues"
    text_dat(parent, "build_report", report, x, y + 2)
    print(f"[{title}] built in {parent.path}. Viewer: {out.path}")
    print(f"[{title}] {len(issues)} issue(s):" + ("" if not issues else "\n  " + "\n  ".join(issues)))
    dump([o for o in parent.children if o.OPType in WATCH], title)
    if viewer:
        try:
            out.openViewer()
        except Exception:
            pass
    return out


WATCH = {"geometryCOMP", "constantMAT", "levelTOP", "renderTOP", "bloomTOP", "compositeTOP", "glslTOP",
         "cameraCOMP", "videodeviceinTOP", "scriptCHOP", "executeDAT", "resolutionTOP", "moviefileinTOP"}
