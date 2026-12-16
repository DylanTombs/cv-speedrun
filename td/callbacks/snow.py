"""Script CHOP callbacks: gentle falling snow in screen space (not moved by the hands)."""
import numpy as np

STATE = {}   # persists between cooks (storing on the op itself causes a cook-dependency loop)

N = 700
HALF_W, HALF_H = 8.0, 4.5      # matches the ortho camera (16 x 9 units)


def _write(scriptOp, cols):
    n = len(next(iter(cols.values())))
    scriptOp.clear()
    scriptOp.numSamples = n
    for name, vals in cols.items():
        c = scriptOp.appendChan(name)
        try:
            c.vals = [float(v) for v in vals]
        except Exception:
            for i, v in enumerate(vals):
                c[i] = float(v)


def frame(st, now):
    if st is None:
        rng = np.random.default_rng(3)
        st = {"x": rng.uniform(-HALF_W, HALF_W, N), "y": rng.uniform(-HALF_H, HALF_H, N),
              "v": rng.uniform(0.25, 0.7, N), "ph": rng.random(N) * 6.28, "s": rng.uniform(0.5, 1.4, N), "t": now}
    dt = min(max(now - st["t"], 0.0), 0.1)
    st["t"] = now
    st["y"] = st["y"] - st["v"] * dt
    wrap = st["y"] < -HALF_H - 0.2
    st["y"][wrap] += 2 * HALF_H + 0.4
    x = st["x"] + 0.25 * np.sin(now * 0.7 + st["ph"])
    return st, x


def onCook(scriptOp):
    st, x = frame(STATE.get("st"), absTime.seconds)
    STATE["st"] = st
    b = 0.35 * st["s"]
    _write(scriptOp, {"tx": x, "ty": st["y"], "tz": np.zeros(N), "r": b, "g": b, "b": b * 1.05,
                      "a": np.ones(N), "sx": st["s"], "sy": st["s"], "sz": st["s"]})
