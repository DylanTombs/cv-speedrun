"""Script CHOP callbacks: Lorenz attractor as instance channels (tx ty tz r g b a sx sy sz).

Same physics/controls as the Python demo: left-hand spread -> rho, dial -> time speed, pinch -> twin.
`op` and `absTime` are TouchDesigner globals.
"""
import numpy as np

STATE = {}   # persists between cooks (storing on the op itself causes a cook-dependency loop)

HANDS = "/project1/cvs_hands/out"
SIGMA, BETA = 10.0, 8.0 / 3.0
RHO_RANGE = (12.0, 38.0)
DT, STEPS, MAX_STEPS = 0.005, 10, 40
TRAIL, TWIN = 5000, 2000
LO = np.array([-22.0, -28.0, 0.0], np.float32)
HI = np.array([22.0, 28.0, 52.0], np.float32)
OLD, NEW = np.array([0.24, 0.67, 0.78]), np.array([0.78, 0.35, 0.96])            # RGB cyan -> violet
TWIN_OLD, TWIN_NEW = np.array([0.67, 0.43, 0.16]), np.array([1.0, 0.88, 0.59])  # dim -> bright gold


def lorenz(s, rho):
    x, y, z = s[..., 0], s[..., 1], s[..., 2]
    return np.stack([SIGMA * (y - x), x * (rho - z) - y, x * y - BETA * z], axis=-1)


def rk4(s, h, rho):
    k1 = lorenz(s, rho)
    k2 = lorenz(s + k1 * h / 2, rho)
    k3 = lorenz(s + k2 * h / 2, rho)
    k4 = lorenz(s + k3 * h, rho)
    return s + (k1 + 2 * k2 + 2 * k3 + k4) * h / 6


def _init():
    s, pts = np.array([1.0, 1.0, 20.0], np.float32), []
    for _ in range(TRAIL):
        s = rk4(s, DT, 28.0)
        pts.append(s)
    return {"trail": np.array(pts, np.float32), "twin": None, "t": None, "rho": 28.0, "taps": None, "acc": 0.0}


def _hand(name, default=0.0):
    h = op(HANDS)
    c = h[name] if h is not None else None
    return float(c.eval()) if c is not None else default


def _colours(n, old, new):
    t = np.linspace(0.0, 1.0, n)[:, None]
    return (old * (1 - t) + new * t) * (0.3 + 0.7 * t)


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


def step(st, now, active, spread, dial, taps):
    """Advance the simulation; pure function of inputs (testable outside TouchDesigner)."""
    dt = 0.0 if st["t"] is None else min(max(now - st["t"], 0.0), 0.1)
    st["t"] = now
    if active:
        target = RHO_RANGE[0] + spread * (RHO_RANGE[1] - RHO_RANGE[0])
        st["rho"] += (target - st["rho"]) * min(1.0, dt * 4)
    speed = (1.0 + dial * 2.0 if dial > 0 else 1.0 + dial) if active else 1.0
    if st["taps"] is None:
        st["taps"] = taps
    elif taps != st["taps"]:
        st["taps"] = taps
        st["twin"] = (st["trail"][-1] + np.array([1e-3, 0, 0], np.float32))[None]
    st["acc"] += STEPS * max(speed, 0.0) * dt * 60.0
    n = min(int(st["acc"]), MAX_STEPS)
    st["acc"] -= int(st["acc"])
    s, t, new, new_t = st["trail"][-1], None if st["twin"] is None else st["twin"][-1], [], []
    for _ in range(n):
        s = rk4(s, DT, st["rho"])
        new.append(s)
        if t is not None:
            t = rk4(t, DT, st["rho"])
            new_t.append(t)
    if n:
        st["trail"] = np.concatenate([st["trail"][n:], np.array(new, np.float32)])
        if t is not None:
            st["twin"] = np.concatenate([st["twin"], np.array(new_t, np.float32)])[-TWIN:]
    return st


def instances(st):
    pts = [st["trail"]]
    cols = [_colours(len(st["trail"]), OLD, NEW)]
    if st["twin"] is not None:
        pts.append(st["twin"])
        cols.append(_colours(len(st["twin"]), TWIN_OLD, TWIN_NEW))
    p = np.concatenate(pts)
    rgb = np.concatenate(cols)
    nrm = (p - LO) / (HI - LO) * 2 - 1
    size = np.ones(len(p))
    size[len(st["trail"]) - 1] = 4.0  # bright head
    if st["twin"] is not None:
        size[-1] = 4.0
    return {"tx": nrm[:, 0], "ty": nrm[:, 2], "tz": nrm[:, 1],
            "r": rgb[:, 0], "g": rgb[:, 1], "b": rgb[:, 2], "a": np.ones(len(p)),
            "sx": size, "sy": size, "sz": size}


def onCook(scriptOp):
    st = STATE.get("st") or _init()
    st = step(st, absTime.seconds, _hand("control_active") > 0.5, _hand("control_spread", 0.6),
              _hand("control_dial"), int(_hand("control_taps")))
    STATE["st"] = st
    _write(scriptOp, instances(st))
