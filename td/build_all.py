"""TouchDesigner: build all four effects + a switcher. Run in the Textport:
    import runpy; runpy.run_path('/Users/dylantombs/cv-speedrun/td/build_all.py')
Needs `./run osc`. With TouchDesigner in front: 1 attractor, 2 tree, 3 lens, 4 depth, E lens effect.
Only the selected effect runs. Diagnostics go to cache/td_report.txt.
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tdkit  # noqa: E402

importlib.reload(tdkit)
if os.path.exists(tdkit.REPORT):
    os.remove(tdkit.REPORT)

EFFECTS = ["attractor", "tree", "lens", "depth"]
LENS_EFFECTS = 4

KEYS = """
# Keyboard In DAT callbacks: 1-4 pick the effect, E cycles the lens effect.
def onKey(dat, key, character, *args, **kwargs):
    st = op('state')
    if st is None or not character:
        return
    state = kwargs.get('state', args[9] if len(args) > 9 else True)
    if not state:
        return  # act on key down only
    if character in '1234':
        st.par.value0 = int(character) - 1
    elif character in 'eE':
        st.par.value1 = (int(st.par.value1.eval()) + 1) % __N__
""".replace("__N__", str(LENS_EFFECTS))


def build():
    outs = []
    for name in EFFECTS:
        mod = importlib.import_module(f"build_{name}")
        importlib.reload(mod)
        try:
            mod.build(viewer=False)
        except Exception as err:  # keep going so one broken effect doesn't block the rest
            print(f"[{name}] build failed: {err}")
        outs.append(f"{tdkit.ROOT}/cvs_{name}/OUT")
    comp = tdkit.container("cvs_show")
    st = tdkit.mk(comp, "constantCHOP", "state", 0, 5)
    tdkit.setp(st, name0="index", value0=0, name1="lens_effect", value1=0)
    cb = tdkit.text_dat(comp, "keys_callbacks", KEYS, 1, 6)
    keys = tdkit.mk(comp, "keyboardinDAT", "keys", 1, 5)
    tdkit.setp(keys, callbacks=cb.path)
    selects = []
    for i, path in enumerate(outs):
        sel = tdkit.mk(comp, "selectTOP", f"in_{EFFECTS[i]}", 0, i)
        tdkit.setp(sel, top=path)
        selects.append(sel)
    sw = tdkit.mk(comp, "switchTOP", "switch", 1, 1)
    for i, sel in enumerate(selects):
        tdkit.wire(sel, sw, i)
    tdkit.expr(sw, index=tdkit.state("index"))
    tdkit.finish(comp, sw, "switcher", 2, 1)


build()
