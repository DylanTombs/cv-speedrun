"""Diagnostics: save what every stage of each effect currently shows, plus operator errors and hand values.
Run in the Textport:
    import runpy; runpy.run_path('/Users/dylantombs/cv-speedrun/td/snapshot.py')
Writes cache/td_snap/*.png and cache/td_snap/report.txt.
"""
import os

import td

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "cache", "td_snap")
CONTAINERS = ["cvs_camera", "cvs_hands", "cvs_attractor", "cvs_tree", "cvs_lens", "cvs_depth", "cvs_show"]
STAGES = ["out", "webcam", "mirror", "dim", "render", "bloom", "glow_add", "comp", "lens", "OUT"]


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        os.remove(os.path.join(OUT, f))
    lines = []
    for name in CONTAINERS:
        comp = td.op(f"/project1/{name}")
        if comp is None:
            lines.append(f"{name}: MISSING")
            continue
        for o in comp.findChildren(depth=1):
            errs, warns = o.errors(), o.warnings()
            if errs or warns:
                lines.append(f"{o.path}: errors={errs!r} warnings={warns!r}")
        for stage in STAGES:
            o = comp.op(stage)
            if o is not None and o.family == "TOP":
                try:
                    o.save(os.path.join(OUT, f"{name}_{stage}.png"))
                    lines.append(f"{o.path}: saved {o.width}x{o.height}")
                except Exception as err:
                    lines.append(f"{o.path}: save failed {err}")
        for chop in ("out", "lorenz", "tree", "state"):
            o = comp.op(chop)
            if o is not None and o.family == "CHOP":
                vals = {c.name: round(float(c.eval()), 3) for c in o.chans()[:40]}
                lines.append(f"{o.path}: {o.numChans} chans x {o.numSamples} samples {vals}")
    with open(os.path.join(OUT, "report.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"snapshot saved to {OUT}")


main()
