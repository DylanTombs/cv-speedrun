"""Script CHOP callbacks: your clip as a 3D point cloud (colour from the video, z from its depth video).

Reads two small TOPs next to it ('small_color', 'small_depth', e.g. 160x90). Left hand: finger spread ->
depth strength; pinch -> the cloud bursts outward and settles back. Right hand rotates / zooms the
Geometry COMP. `op` and `absTime` are TouchDesigner globals.
"""
import numpy as np

STATE = {}   # persists between cooks (storing on the op itself causes a cook-dependency loop)

HANDS = "/project1/cvs_hands/out"
HALF_W, HALF_H = 8.0, 4.5
DEPTH_RANGE = (0.6, 4.0)
BURST = 3.0           # units the burst pushes points outward
BURST_DECAY = 1.6     # per second


def _hand(name, default=0.0):
    h = op(HANDS)
    c = h[name] if h is not None else None
    return float(c.eval()) if c is not None else default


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


def frame(st, color, depth, now, active, spread, taps):
    """color: (h, w, >=3) floats 0..1, depth: (h, w, >=1) 0..1 (near = bright); rows bottom-up like TD."""
    dt = 0.0 if st["t"] is None else min(max(now - st["t"], 0.0), 0.1)
    st["t"] = now
    if active:
        target = DEPTH_RANGE[0] + min(max(spread, 0.0), 1.0) * (DEPTH_RANGE[1] - DEPTH_RANGE[0])
        st["depth"] += (target - st["depth"]) * min(1.0, dt * 3)
    if st["taps"] is None:
        st["taps"] = taps
    elif taps != st["taps"]:
        st["taps"], st["burst"] = taps, 1.0
    st["burst"] = max(0.0, st["burst"] - BURST_DECAY * dt)
    h, w = depth.shape[:2]
    ys, xs = np.mgrid[0:h, 0:w]
    x = (xs / max(w - 1, 1) - 0.5) * 2 * HALF_W
    y = (ys / max(h - 1, 1) - 0.5) * 2 * HALF_H
    z = (depth[..., 0] - 0.5) * st["depth"]
    pos = np.stack([x, y, z], axis=-1).reshape(-1, 3)
    if st["burst"] > 0:
        b = st["burst"] ** 2
        d = pos / (np.linalg.norm(pos, axis=1, keepdims=True) + 1e-6)
        jitter = np.sin(np.arange(len(pos)) * 12.9898) * 0.5 + 1.0
        pos = pos + d * (BURST * b * jitter)[:, None]
    rgb = color[..., :3].reshape(-1, 3)
    return pos, rgb


def onCook(scriptOp):
    ctop, dtop = op("small_color"), op("small_depth")
    if ctop is None or dtop is None:
        return
    color, depth = ctop.numpyArray(), dtop.numpyArray()
    if color is None or depth is None:
        return
    st = STATE.get("st") or {"t": None, "depth": 2.0, "taps": None, "burst": 0.0}
    pos, rgb = frame(st, color, depth, absTime.seconds, _hand("control_active") > 0.5,
                     _hand("control_spread", 0.4), int(_hand("control_taps")))
    STATE["st"] = st
    one = np.ones(len(pos))
    _write(scriptOp, {"tx": pos[:, 0], "ty": pos[:, 1], "tz": pos[:, 2],
                      "r": rgb[:, 0], "g": rgb[:, 1], "b": rgb[:, 2], "a": one, "sx": one, "sy": one, "sz": one})
