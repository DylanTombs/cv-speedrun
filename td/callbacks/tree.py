"""Script CHOP callbacks: a particle Christmas tree as instance channels (tx ty tz r g b a sx sy sz).

Left hand: finger spread builds the tree (0 = a spark, 1 = full tree, built bottom -> top);
pinch ignites the lights in a wave from the bottom and lights the star. Right hand moves / spins /
zooms it via the Geometry COMP transform. `op` and `absTime` are TouchDesigner globals.
"""
import numpy as np

STATE = {}   # persists between cooks (storing on the op itself causes a cook-dependency loop)

HANDS = "/project1/cvs_hands/out"
N = 5200
TURNS = 11
SPARK = np.array([0.0, -0.2, 0.0])
WARM = np.array([1.0, 0.82, 0.55])                    # unlit: warm white
ORNAMENTS = np.array([[1.0, 0.25, 0.2], [1.0, 0.75, 0.3], [0.95, 0.95, 1.0], [0.45, 1.0, 0.55]])
STAR = np.array([1.0, 0.92, 0.6])
WAVE_SPEED = 0.9                                      # tree heights per second


def layout(seed=7):
    """Static tree: spiral garland + scattered fill inside a cone. y in [-1, 1]."""
    rng = np.random.default_rng(seed)
    t = np.sort(rng.random(N))
    height = -1.0 + 2.0 * t
    radius = (1.0 - t) * 0.72 * np.where(rng.random(N) < 0.55, 1.0, np.sqrt(rng.random(N)))
    angle = t * TURNS * 2 * np.pi + rng.normal(0, 0.12, N) + np.where(rng.random(N) < 0.5, 0, np.pi)
    pts = np.stack([np.cos(angle) * radius, height, np.sin(angle) * radius], axis=1)
    pts = np.vstack([pts, [[0.0, 1.06, 0.0]]])        # star
    return {"p": pts, "t": np.append(t, 1.0), "orn": rng.integers(0, len(ORNAMENTS), N + 1),
            "is_orn": rng.random(N + 1) < 0.18, "phase": rng.random(N + 1) * 6.28, "freq": 1.5 + rng.random(N + 1) * 3}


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


def frame(st, lay, now, active, spread, taps, any_hands=True):
    dt = 0.0 if st["t"] is None else min(max(now - st["t"], 0.0), 0.1)
    st["t"] = now
    if active:
        st["build"] += (min(max(spread, 0.0), 1.0) - st["build"]) * min(1.0, dt * 3)
    elif not any_hands:
        st["build"] = min(1.0, st["build"] + dt * 0.25)  # idle: build itself so it never sits as a spark
    if st["taps"] is None:
        st["taps"] = taps
    elif taps != st["taps"]:
        st["taps"], st["lit_at"] = taps, now
    # build bottom -> top: each point flies out of the spark when the build passes its height
    k = np.clip((st["build"] * 1.35 - lay["t"] * 0.35 - 0.0) * 2.0, 0, 1)
    k = k * k * (3 - 2 * k)
    swirl = (1 - k) * 4.0
    base = lay["p"]
    c, s = np.cos(swirl), np.sin(swirl)
    rot = np.stack([base[:, 0] * c - base[:, 2] * s, base[:, 1], base[:, 0] * s + base[:, 2] * c], axis=1)
    pos = SPARK + (rot - SPARK) * k[:, None]
    twinkle = 0.55 + 0.45 * np.sin(now * lay["freq"] + lay["phase"])
    colour = np.tile(WARM, (len(base), 1)) * (0.35 + 0.35 * twinkle)[:, None]
    size = np.full(len(base), 1.0)
    if st["lit_at"] is not None:
        wave = (now - st["lit_at"]) * WAVE_SPEED * 2 - 1           # in y units, from y = -1 up
        lit = lay["is_orn"] & (base[:, 1] < wave)
        colour[lit] = ORNAMENTS[lay["orn"][lit]] * (0.6 + 0.6 * twinkle[lit])[:, None]
        size[lit] = 2.2
        if wave > 1.0:
            colour[-1], size[-1] = STAR * 1.6, 9.0 + 1.5 * np.sin(now * 3)
    if not (st["lit_at"] is not None and size[-1] > 2):
        colour[-1] = WARM * 0.3
    # unbuilt points all sit in the spark: keep them tiny and faint or thousands add up to a white blob
    colour *= (k * 0.97 + 0.03)[:, None]
    size *= 0.35 + 0.65 * k
    return pos, colour, size


def onCook(scriptOp):
    lay = STATE.get("layout")
    if lay is None:
        lay = layout()
        STATE["layout"] = lay
    st = STATE.get("st") or {"t": None, "build": 0.0, "taps": None, "lit_at": None}
    pos, colour, size = frame(st, lay, absTime.seconds, _hand("control_active") > 0.5,
                              _hand("control_spread", 0.0), int(_hand("control_taps")), _hand("hand_count") > 0)
    STATE["st"] = st
    _write(scriptOp, {"tx": pos[:, 0], "ty": pos[:, 1], "tz": pos[:, 2],
                      "r": colour[:, 0], "g": colour[:, 1], "b": colour[:, 2], "a": np.ones(len(pos)),
                      "sx": size, "sy": size, "sz": size})
