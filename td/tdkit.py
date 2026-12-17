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


def ensure_root():
    """Our containers live in /project1 (created if this project, e.g. the plugin's example, has none)."""
    if td.op(ROOT) is None:
        td.op("/").create(_type("baseCOMP"), ROOT.strip("/"))
    return td.op(ROOT)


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


WATCH = {"geometryCOMP", "renderTOP", "glslTOP", "glslmultiTOP", "glslPOP", "cameraCOMP", "moviefileinTOP"}
