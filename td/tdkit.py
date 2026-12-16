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
            p.mode = td.ParMode.EXPRESSION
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
    "lens_active": 0, "lens_effect": 0,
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


def ch(name):
    """Expression reading a hands channel, e.g. ch('move_zoom')."""
    return f"op('{HANDS}/out')['{name}']"


# ---------------------------------------------------------------- 3D + render helpers

def every_frame(parent, targets, x=0, y=3):
    """Execute DAT that force-cooks the given operators each frame (for time-based Script CHOPs)."""
    code = "def onFrameStart(frame):\n" + "".join(f"    op('{t.path}').cook(force=True)\n" for t in targets)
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
    setp(m, colorr=1, colorg=1, colorb=1, alpha=1, blending=True, srcblend="one", destblend="one",
         depthtest=False, writedepth=False)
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


def camera_feed(parent, dim=0.6, x=0, y=0):
    """Webcam, mirrored like the tracker's preview, dimmed so the effect reads."""
    cam = mk(parent, "videodeviceinTOP", "webcam", x, y)
    flip = mk(parent, "flipTOP", "mirror", x + 1, y)
    setp(flip, flipx=True)
    wire(cam, flip)
    lvl = mk(parent, "levelTOP", "dim", x + 2, y)
    setp(lvl, brightness1=dim)
    wire(flip, lvl)
    return lvl


def composite_add(parent, a, b, x=0, y=0, name="comp"):
    c = mk(parent, "compositeTOP", name, x, y)
    setp(c, operand="add", outputresolution="custom", resolutionw=W, resolutionh=H)
    wire(a, c, 0)
    wire(b, c, 1)
    return c


def finish(parent, last, title, x=0, y=0):
    out = mk(parent, "nullTOP", "OUT", x, y)
    wire(last, out)
    report = "\n".join(issues) if issues else "no issues"
    text_dat(parent, "build_report", report, x, y + 2)
    print(f"[{title}] built in {parent.path}. Viewer: {out.path}")
    print(f"[{title}] {len(issues)} issue(s):" + ("" if not issues else "\n  " + "\n  ".join(issues)))
    try:
        out.openViewer()
    except Exception:
        pass
    return out
