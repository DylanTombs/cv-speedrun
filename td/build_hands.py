"""TouchDesigner: /project1/cvs_hands, the MediaPipe plugin's hand channels turned into the hands contract.

Open third_party/mediapipe-td/MediaPipe TouchDesigner.toe, then in the Textport:
    import runpy; runpy.run_path('/Users/dylantombs/cv-speedrun/td/build_hands.py')
Every effect reads /project1/cvs_hands/out (channel list: td/agents/00-shared-brief.md).

Python only builds the network; every frame is CHOP nodes. How it flows, left to right:
    plugin joints -> measure (distances, angles) -> One Euro filters per hand -> roles
    right hand -> grab / zoom / twist (state kept by a Feedback CHOP), left hand -> controls, both -> lens
Started from the plugin's own hand_tracking example (MediaPipe/hands DAT -> hand_tracking component).
"""
import importlib
import os
import sys

import td

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tdkit  # noqa: E402

importlib.reload(tdkit)
from tdkit import H, ORTHO_W, REPO, W, container, ensure_root, expr, finish, issues, mk, setp, wire  # noqa: E402

PLUGIN_DIRS = [os.path.join(REPO, "third_party", "mediapipe-td"),
               os.path.expanduser("~/cv-speedrun/third_party/mediapipe-td")]   # worktrees don't hold the plugin
MEDIAPIPE = "/project1/MediaPipe"
ORTHO_H = ORTHO_W * H / W
ASPECT = H / W

# --- tuning (same numbers as cvspeedrun/demos/manipulate.py and controls.py) ---
PINCH_ON, PINCH_OFF = 0.25, 0.45          # pinch distance / palm length (live: pinches reach 0.05-0.17)
OPEN_ON, OPEN_OFF = 1.30, 1.20            # fingertip reach / palm length: above = open hand, below = fist
FIST_SCORE = 0.5                          # plugin Closed_Fist score that also lets go
ZOOM_DEADZONE, ZOOM_RANGE = 0.06, (1 / 3, 2.857)
ANGLE_DEADZONE = 5.0                      # degrees
FLIP_SPEED, FLIP_SETTLE = 1500.0, 0.12     # degrees per second no wrist reaches: the tracker flipped the hand; seconds to wait
TURN_ON, TURN_OFF = 1.45, 1.35            # finger reach: rotation stops before the hand is closed enough to let go
COAST = 0.8                               # spin kept per frame while rotation is paused
ROLL_GAIN, YAW_GAIN = -1.3, 1.4           # td_rz turns anticlockwise for positive values
THROW_MIN, SPIN_MAX, DAMP = 1.146, 5.73, 0.93   # degrees per frame at 60 fps (1.2 and 6 rad/s)
SPREAD_RANGE, SPREAD_IDLE = (0.6, 1.6), 0.6
DIAL_DEGREES = 60.0
APPEAR = 0.12                             # seconds a hand must be seen before it counts (ignores false detections)
TAP_GAP = 0.15                            # seconds: a tracking blink can't count as a second pinch
LENS_MIN_AREA = 600 / (W * H)
#          cutoff Hz (lower = steadier), speed coefficient (higher = less lag on fast moves)
FILTERS = {"pos": (1.0, 10.0), "size": (0.4, 2.5), "angle": (1.0, 0.03), "spread": (0.8, 0.5)}

TIPS = ["thumb_tip", "index_finger_tip", "middle_finger_tip", "ring_finger_tip", "pinky_tip"]
PALM = ["wrist", "index_finger_mcp", "middle_finger_mcp", "ring_finger_mcp", "pinky_mcp"]
SLOT = {"l": "h2", "r": "h1"}             # "Lock H1 & H2 Handedness", swapped: on the mirrored webcam the plugin
                                          # calls your left hand Right (checked live, 2026-12-17)
SIDES = ("l", "r")
CURSOR = ("x", "y", "tx", "ty", "active", "down", "speed")
CONTRACT = (["hand_count"] + [f"cursor_{s}_{c}" for s in ("r", "l") for c in CURSOR]
            + ["move_holding", "td_x", "td_y", "move_zoom", "td_rx", "td_ry", "td_rz",
               "control_active", "control_spread", "control_dial", "control_pinch", "control_taps", "lens_active"]
            + [f"lens_c{i}{a}" for i in range(4) for a in "xy"])


class Net:
    """Small CHOP-building helper: one method per node type, laid out in labelled columns."""

    def __init__(self, comp):
        self.comp, self.col, self.row = comp, 0, 0

    def column(self):
        self.col, self.row = self.col + 1, 0

    def node(self, typ, name, *inputs, **pars):
        o = mk(self.comp, typ, name, self.col, self.row)
        self.row += 1
        for i, src in enumerate(inputs):
            wire(src, o, i)
        setp(o, **pars)
        return o

    def pick(self, name, src, channels, names=None):
        pars = {"chops": src.path, "channames": " ".join(channels)}
        if names:
            pars.update(renamefrom="*", renameto=" ".join(names))
        return self.node("selectCHOP", name, **pars)

    def math(self, name, *inputs, **pars):
        return self.node("mathCHOP", name, *inputs, **pars)

    def last(self, src):
        """Keep only the newest sample: a dropped frame gives several, and the state loop wants one."""
        return self.node("trimCHOP", f"{src.name}_now", src, relative="cur", start=0, end=0)

    def merge(self, name, *inputs):
        return self.node("mergeCHOP", name, *inputs)

    def rename(self, name, src, names):
        return self.node("renameCHOP", name, src, renamefrom="*", renameto=" ".join(names))

    def constant(self, name, **values):
        o = self.node("constantCHOP", name)
        o.seq.const.numBlocks = len(values)
        for i, (k, v) in enumerate(values.items()):
            setp(o, **{f"const{i}name": k, f"const{i}value": v})
        return o

    def logic(self, name, src, convert):
        return self.last(self.node("logicCHOP", name, src, convert=convert))

    def invert(self, name, src):
        return self.math(name, src, gain=-1, postoff=1)

    def hold(self, name, src, trigger, sample="offtoon"):
        return self.last(self.node("holdCHOP", name, src, trigger, sample=sample))

    def schmitt(self, name, src, on, off):
        """On above `on`, off below `off`: no flicker in between."""
        return self.last(self.node("triggerCHOP", name, src, threshup=on, threshdown=off, attack=0, peaklen=0,
                                   decay=0, sustain=1, release=0))

    def switch(self, name, index, *options):
        return self.node("switchCHOP", name, index, *options, indexfirst=True)

    def blend(self, name, on, when_off, when_on):
        """Like switch, but both inputs always cook (a Switch CHOP skips the idle one, so Hold nodes miss edges)."""
        count = self.merge(f"{name}_on", *[on] * when_on.numChans)
        yes = self.math(f"{name}_yes", when_on, count, chopop="mul")
        no = self.math(f"{name}_no", when_off, self.invert(f"{name}_off", count), chopop="mul")
        return self.math(name, yes, no, chopop="add")

    def steady(self, name, src):
        """1 while src keeps its value, 0 on the frame it changes. (Slope always cooks; Feedback outside a loop doesn't.)"""
        slope = self.last(self.node("slopeCHOP", f"{name}_change", src, type="slope", method="pc"))
        return self.invert(name, self.logic(f"{name}_changed", slope, "nonzero"))

    def deadzone(self, name, src, size):
        """0 inside +-size, continuous outside."""
        inside = self.node("limitCHOP", f"{name}_inside", src, type="clamp", min=-size, max=size)
        return self.math(name, src, inside, chopop="sub")


# ---------------------------------------------------------------- plugin

def plugin_file(name):
    for d in PLUGIN_DIRS:
        path = os.path.join(d, "toxes", name)
        if os.path.exists(path):
            return path
    raise FileNotFoundError(f"{name} not found in {PLUGIN_DIRS}")


def mediapipe(load):
    """The plugin's camera + tracking component. Loading it turns the webcam on, so only on request."""
    root = ensure_root()
    mp = td.op(MEDIAPIPE)
    if mp is None and load:
        mp = root.loadTox(plugin_file("MediaPipe.tox"))
        mp.name, mp.nodeX, mp.nodeY = "MediaPipe", -900, 0
    if mp is None:
        issues.append(f"no {MEDIAPIPE}: open the plugin's example project, or build(camera=True)")
        return None
    # mirrored like a selfie; hands only, for speed; no skeleton drawn over the video
    setp(mp, Wflip=True, Showoverlays=False, Detectgestures=True, Gnumhands=2)
    setp(mp, **{k: False for k in ("Detectfaces", "Detectposes", "Detectobjects", "Detectfacelandmarks",
                                   "Detectimages", "Detectsegments", "Detectimageembeddings")})
    return mp


def hand_source(n):
    """Our own copy of the plugin's hand_tracking component, fed by MediaPipe/hands."""
    data = mk(n.comp, "selectDAT", "mp_hands", 0, -2)
    setp(data, dat=f"{MEDIAPIPE}/hands")
    tracking = n.comp.loadTox(plugin_file("hand_tracking.tox"))
    tracking.name, tracking.nodeX, tracking.nodeY = "hand_tracking", 220, 320
    for par, value in (("Maxhands", 2), ("w", W), ("h", H)):     # these follow the example project by default
        p = getattr(tracking.par, par)
        p.mode, p.val = type(p.mode).CONSTANT, value
    setp(tracking, Lockhandedness=True)
    wire(data, tracking)
    return tracking


# ---------------------------------------------------------------- measuring

def pairs_for(side):
    """Joint pairs whose distance or direction we need: (name, from, to, use depth)."""
    across = ("pinky_mcp", "index_finger_mcp") if side == "l" else ("index_finger_mcp", "pinky_mcp")
    out = [("palm", "wrist", "middle_finger_mcp", True), ("palm2d", "wrist", "middle_finger_mcp", False),
           ("width2d", "index_finger_mcp", "pinky_mcp", False),
           ("across", *across, True)]     # points screen-right when the palm faces the camera, on both hands
    out += [(f"reach{i}", "wrist", t, True) for i, t in enumerate(TIPS[1:])]
    return out + [(f"tip{i}", "centre", t, True) for i, t in enumerate(TIPS)]


def measure(n, tracking):
    """One batch of nodes measures every pair on both hands at once (one channel per pair)."""
    joints, gestures, helpers = (tracking.op(k) for k in ("normalized_data", "gestures", "helpers"))
    xyz = [f"{h}:{{}}:{a}" for h in SLOT.values() for a in "xyz"]
    tips = [n.pick(f"tips{i}", joints, [c.format(t) for c in xyz]) for i, t in enumerate(TIPS)]
    n.column()
    centre = n.rename("tip_centre", n.math("tip_mean", *tips, chopop="avg"), [c.format("centre") for c in xyz])
    points = n.merge("points", joints, centre)
    n.column()
    pairs = [(s, *p) for s in SIDES for p in pairs_for(s)]
    names = [f"{s}_{name}" for s, name, *_ in pairs]
    delta = {}
    for a in "xyz":
        ends = [[f"{SLOT[s]}:{p[k]}:{a}" for s, _, *p in pairs] for k in (0, 1)]
        if a == "z":      # flat pairs: same channel on both ends, so depth cancels out
            ends[1] = [e0 if not p[2] else e1 for e0, e1, (_, _, *p) in zip(*ends, pairs)]
        start, end = (n.pick(f"{k}_{a}", points, e, names) for k, e in zip(("from", "to"), ends))
        delta[a] = n.math(f"delta_{a}", end, start, chopop="sub")
    n.column()
    dy = n.math("delta_y_square", delta["y"], gain=ASPECT)          # same unit as x
    length = dict(preop="square", chopop="add", postop="root")
    dist = n.math("distance", delta["x"], dy, delta["z"], **length)
    plugin_units = n.math("distance_plugin", delta["x"], delta["y"], delta["z"], **length)
    both = lambda *cs: [f"{s}_{c}" for c in cs for s in SIDES]      # noqa: E731
    n.column()
    # finger reach and spread, as a ratio of the palm
    reach = n.math("reach", *[n.pick(f"reach{i}", dist, both(f"reach{i}")) for i in range(4)], chopop="avg")
    spread = n.math("spread", *[n.pick(f"tip{i}", dist, both(f"tip{i}")) for i in range(5)], chopop="avg", gain=2)
    palm = n.pick("palm", dist, both("palm"))
    n.column()
    reach = n.rename("reach_ratio", n.math("reach_div", reach, palm, chopop="div"), both("reach"))
    spread = n.rename("spread_ratio", n.math("spread_div", spread, palm, chopop="div"), both("spread"))
    pinch = n.math("pinch_ratio", n.pick("pinch", helpers, [f"{SLOT[s]}:pinch_midpoint:distance" for s in SIDES],
                                         both("pinch")),
                   n.pick("palm_plugin", plugin_units, both("palm")), chopop="div")
    size = n.math("size", n.pick("size_palm", dist, both("palm2d"), both("size")),
                  n.pick("size_width", dist, both("width2d")), chopop="mul", postop="root")
    angle = dict(func="atan2", angunit="deg")
    roll = n.node("functionCHOP", "roll", n.pick("up_x", delta["x"], both("palm2d"), both("roll")),
                  n.pick("up_y", dy, both("palm2d")), **angle)
    yaw = n.node("functionCHOP", "yaw", n.pick("across_z", delta["z"], both("across"), both("yaw")),
                 n.pick("across_x", delta["x"], both("across")), **angle)
    n.column()
    score = [n.pick(f"label_{k}", joints, [f"{SLOT[s]}:{k}" for s in SIDES], both("active"))
             for k in ("Leftness", "Rightness")]
    seen = n.logic("seen", n.math("label_sum", *score, chopop="add"), "nonzero")
    sure = n.last(n.node("lagCHOP", "seen_for", seen, lag1=APPEAR, lag2=0))
    active = n.math("active", n.logic("sure", n.math("sure_over", sure, postoff=-0.9), "pos"), seen, chopop="mul")
    fist = n.pick("fist_score", gestures, [f"{SLOT[s]}:Closed_Fist" for s in SIDES], both("fist"))
    xy = [(s, a) for s in SIDES for a in "xy"]
    palm_pos = n.math("palm_pos", *[n.pick(f"palm{i}", joints, [f"{SLOT[s]}:{j}:{a}" for s, a in xy],
                                           [f"{s}_palm{a}" for s, a in xy]) for i, j in enumerate(PALM)], chopop="avg")
    tip = n.pick("tip", joints, [f"{SLOT[s]}:index_finger_tip:{a}" for s, a in xy], [f"{s}_tip{a}" for s, a in xy])
    thumb = n.pick("thumb", joints, [f"{SLOT[s]}:thumb_tip:{a}" for s, a in xy], [f"{s}_thumb{a}" for s, a in xy])
    n.column()
    return {"active": active, "fist": fist, "reach": reach, "pinch": pinch,
            "pos": n.merge("raw_pos", palm_pos, tip, thumb), "size": size, "spread": spread,
            "angle": n.merge("raw_angle", roll, yaw)}


def smooth(n, raw):
    """One Euro filter per hand, restarted whenever that hand appears (so it never slides in from 0,0)."""
    live, slices = [], {}
    for s in SIDES:
        for kind, (cutoff, speed) in FILTERS.items():
            f = n.node("filterCHOP", f"{s}_{kind}_euro", n.node("selectCHOP", f"{s}_{kind}", chops=raw[kind].path,
                                                               channames=f"{s}_*"),
                       type="oneeuro", cutoff=cutoff, speedcoeff=speed)
            expr(f, reset=f"op('active')['{s}_active'] == 0")
            slices[s, kind] = f
            live.append(n.last(f))
    n.column()
    return n.merge("smooth", *live), slices


# ---------------------------------------------------------------- right hand: grab, move, zoom, twist

def grab(n, raw, feats):
    opened = n.schmitt("open", raw["reach"], OPEN_ON, OPEN_OFF)
    no_fist = n.invert("no_fist", n.logic("fist", n.math("fist_over", raw["fist"], preoff=-FIST_SCORE), "pos"))
    raw = {**raw, "no_fist": no_fist}
    can_hold = n.math("can_hold", opened, no_fist, raw["active"], chopop="mul")
    n.column()
    # the right hand moves; a lone left hand moves too. Changing hand lets go for one frame, so it re-anchors.
    which = n.invert("use_left", n.pick("right_there", raw["active"], ["r_active"], ["which"]))
    same = n.steady("same_hand", which)
    keys = ["palmx", "palmy", "size", "roll", "yaw"]
    mover = n.switch("mover", which, *[n.pick(f"mover_{s}", feats, [f"{s}_{k}" for k in keys], keys) for s in "rl"])
    holds = n.switch("mover_holds", which, *[n.pick(f"holds_{s}", can_hold, [f"{s}_*"], ["move_holding"]) for s in "rl"])
    holding = n.math("holding", holds, same, chopop="mul")
    return raw, mover, holding, n.math("turning", holding, steady_turn(n, raw, which), chopop="mul")


def steady_turn(n, raw, which):
    """0 while the palm angle can't be trusted: just after a tracker flip, or while the fingers close into a fist."""
    n.column()
    speed = n.last(n.node("slopeCHOP", "angle_speed", raw["angle"], type="slope", method="pc"))
    flips = [n.math(f"angle_speed_{s}", n.pick(f"angles_{s}", speed, [f"{s}_roll", f"{s}_yaw"]), chanop="len",
                    postoff=-FLIP_SPEED) for s in "rl"]
    flip = n.logic("flip", n.switch("flip_hand", which, *flips), "pos")
    since = n.last(n.node("triggerCHOP", "flip_settle", flip, threshup=0.5, threshdown=0.5, attack=0, peaklen=FLIP_SETTLE,
                          decay=0, sustain=0, release=0))
    settled = n.invert("settled", n.logic("unsettled", n.math("flip_or_settle", flip, since, chopop="add"), "nonzero"))
    flat = n.schmitt("flat", raw["reach"], TURN_ON, TURN_OFF)
    flat = n.switch("flat_hand", which, *[n.pick(f"flat_{s}", flat, [f"{s}_*"], ["flat"]) for s in "rl"])
    return n.math("steady_turn", settled, flat, chopop="mul")


def move(n, mover, holding, turning):
    """pose = [x y zoom-1 ry rz | spin_ry spin_rz]. A Feedback CHOP remembers it, so with no hand it just stays."""
    n.column()
    pose_names = ["x", "y", "zoom", "ry", "rz", "vry", "vrz"]
    start = n.constant("pose_start", **{k: 0 for k in pose_names})
    loop = n.node("feedbackCHOP", "pose_loop", start)
    before = n.node("replaceCHOP", "pose_before", start, loop)   # channels exist even before the loop has run
    anchor = n.hold("anchor", mover, holding)            # the hand, at the moment it grabbed
    base = n.hold("base", before, holding)               # the object, at that same moment
    turn_anchor = n.hold("turn_anchor", mover, turning)  # rotation re-grabs on its own after every pause
    turn_base = n.hold("turn_base", before, turning)
    n.column()
    part = lambda name, src, chans: n.pick(name, src, chans)  # noqa: E731
    diff = n.math("hand_moved", mover, anchor, chopop="sub")
    x = n.math("move_x", part("dx", diff, ["palmx"]), gain=ORTHO_W)
    y = n.math("move_y", part("dy", diff, ["palmy"]), gain=ORTHO_H)
    xy = n.node("limitCHOP", "pos_limit", n.math("pos", part("base_xy", base, ["x", "y"]), n.merge("move_xy", x, y),
                                                 chopop="add"), type="clamp", min=-ORTHO_W / 2, max=ORTHO_W / 2)
    n.column()
    ratio = n.math("size_ratio", part("size_hand", mover, ["size"]), part("size_grab", anchor, ["size"]), chopop="div",
                   postoff=-1)
    ratio = n.math("zoom_by", n.deadzone("zoom_dz", ratio, ZOOM_DEADZONE), postoff=1)
    zoom = n.math("zoom", n.math("base_zoom", part("base_z", base, ["zoom"]), postoff=1), ratio, chopop="mul")
    zoom = n.math("zoom_state", n.node("limitCHOP", "zoom_limit", zoom, type="clamp", min=ZOOM_RANGE[0],
                                       max=ZOOM_RANGE[1]), postoff=-1)
    n.column()
    turned = n.math("hand_turned", mover, turn_anchor, chopop="sub")
    turned = n.node("limitCHOP", "turned", part("dangle", turned, ["yaw", "roll"]), type="loop", min=-180, max=180)
    turned = n.deadzone("turn_dz", turned, ANGLE_DEADZONE)
    turn = n.merge("turn", n.math("turn_y", part("dyaw", turned, ["yaw"]), gain=YAW_GAIN),
                   n.math("turn_z", part("droll", turned, ["roll"]), gain=ROLL_GAIN))
    rot = n.math("rot", part("base_rot", turn_base, ["ry", "rz"]), turn, chopop="add")
    n.column()
    # spin measured while holding (smoothed); after a fast flick it keeps turning and decays, a gentle release stops
    rot_before, spin_before = part("rot_before", before, ["ry", "rz"]), part("spin_before", before, ["vry", "vrz"])
    step = n.node("limitCHOP", "step", n.math("step_raw", rot, rot_before, chopop="sub"), type="clamp",
                  min=-SPIN_MAX, max=SPIN_MAX)
    spin = n.math("spin", n.math("spin_old", spin_before, gain=0.6), n.math("spin_new", step, gain=0.4), chopop="add")
    fast = n.logic("fast", n.math("spin_speed", spin_before, chanop="len", postoff=-THROW_MIN), "pos")
    thrown = n.hold("thrown", fast, holding, sample="ontooff")
    n.column()
    glide = n.math("glide", spin_before, n.merge("thrown2", thrown, thrown), chopop="mul")
    free = n.merge("pose_free", part("stay", before, ["x", "y", "zoom"]),
                   n.math("glide_rot", rot_before, glide, chopop="add"), n.math("glide_decay", glide, gain=DAMP))
    turning_now = n.rename("rot_follow", n.merge("follow", rot, spin), pose_names[3:])
    coasting = n.rename("rot_coast", n.merge("coast", n.math("coast_rot", rot_before, spin_before, chopop="add"),
                                             n.math("coast_decay", spin_before, gain=COAST)), pose_names[3:])
    held = n.merge("pose_held", xy, zoom, n.blend("rot_held", turning, coasting, turning_now))
    pose = n.blend("pose", holding, n.rename("free", free, pose_names), n.rename("held", held, pose_names))
    for o in (pose, holding):                            # Reset: forget the pose and let go, so the hand re-anchors
        expr(o, gain="0 if parent().par.Reset else 1")
    wire(pose, loop)                                     # close the loop
    n.column()
    rotation = n.pick("out_rot", pose, ["ry", "rz"], ["td_ry", "td_rz"])
    return [holding, n.pick("out_pos", pose, ["x", "y"], ["td_x", "td_y"]),
            n.math("out_zoom", n.pick("pose_zoom", pose, ["zoom"], ["move_zoom"]), postoff=1),
            n.constant("out_rx", td_rx=0), rotation]


# ---------------------------------------------------------------- cursors, left-hand controls, lens

def cursors(n, raw, feats, slices):
    n.column()
    near = n.math("pinch_near", n.invert("pinch_inv", raw["pinch"]), raw["active"], chopop="mul")   # absent hand = 0
    down = n.math("down", n.schmitt("pinching", near, 1 - PINCH_ON, 1 - PINCH_OFF), raw["active"], raw["no_fist"],
                  chopop="mul")                          # a fist also brings thumb and index together: not a click
    steady = n.steady("active_steady", raw["active"])
    outs = []
    for s in SIDES:
        there = n.pick(f"{s}_there", raw["active"], [f"{s}_active"])
        # when a hand leaves, its cursor stays where it was last seen
        pos = n.hold(f"{s}_cursor", n.pick(f"{s}_tip", feats, [f"{s}_tipx", f"{s}_tipy"]), there, sample="whileon")
        ortho = lambda name, src, a, g, off: n.math(name, n.pick(f"{name}_in", src, [f"{s}_tip{a}"]), gain=g, postoff=off)  # noqa: E731,B023
        outs += [n.rename(f"{s}_xy", n.merge(f"{s}_xy_m", ortho(f"{s}_x", pos, "x", 1, 0), ortho(f"{s}_y", pos, "y", -1, 1)),
                          [f"cursor_{s}_x", f"cursor_{s}_y"]),
                 n.rename(f"{s}_txy", n.merge(f"{s}_txy_m", ortho(f"{s}_tx", pos, "x", ORTHO_W, -ORTHO_W / 2),
                                              ortho(f"{s}_ty", pos, "y", ORTHO_H, -ORTHO_H / 2)),
                          [f"cursor_{s}_tx", f"cursor_{s}_ty"])]
        slope = n.last(n.node("slopeCHOP", f"{s}_slope", slices[s, "pos"], type="slope", method="pc"))
        parts = n.merge(f"{s}_velocity", n.math(f"{s}_vx", n.pick(f"{s}_vx_in", slope, [f"{s}_tipx"]), gain=ORTHO_W),
                        n.math(f"{s}_vy", n.pick(f"{s}_vy_in", slope, [f"{s}_tipy"]), gain=ORTHO_H))
        settled = n.pick(f"{s}_settled", steady, [f"{s}_active"])
        outs.append(n.rename(f"{s}_speed", n.math(f"{s}_speed_m", n.math(f"{s}_speed_len", parts, chanop="len"), there,
                                                  settled, chopop="mul"), [f"cursor_{s}_speed"]))
        n.column()
    outs += [n.pick("out_active", raw["active"], ["r_active", "l_active"], ["cursor_r_active", "cursor_l_active"]),
             n.pick("out_down", down, ["r_*", "l_*"], ["cursor_r_down", "cursor_l_down"]),
             n.math("hand_count_m", raw["active"], chanop="add")]
    outs[-1] = n.rename("out_count", outs[-1], ["hand_count"])
    return outs, down


def controls(n, raw, feats, down):
    n.column()
    both = n.rename("both", n.math("both_m", raw["active"], chanop="mul"), ["control_active"])   # a lone hand moves instead
    clamp = lambda name, src, lo, hi: n.node("limitCHOP", name, src, type="clamp", min=lo, max=hi)  # noqa: E731
    spread = clamp("spread_01", n.math("spread_map", n.pick("l_spread_in", feats, ["l_spread"], ["control_spread"]),
                                       fromrange1=SPREAD_RANGE[0], fromrange2=SPREAD_RANGE[1]), 0, 1)
    dial = clamp("dial_11", n.math("dial_map", n.pick("l_roll_in", feats, ["l_roll"], ["control_dial"]),
                                   gain=1 / DIAL_DEGREES), -1, 1)
    values = n.switch("control_values", both, n.constant("control_idle", control_spread=SPREAD_IDLE, control_dial=0),
                      n.merge("control_live", spread, dial))
    pinch = n.math("control_pinch", n.pick("l_down", down, ["l_*"], ["control_pinch"]), both, chopop="mul")
    taps = n.last(n.node("countCHOP", "taps", pinch, threshup=0.5, threshdown=0.5, retrigger=TAP_GAP))
    return [both, values, pinch, n.rename("out_taps", taps, ["control_taps"])], both


def lens(n, feats, both):
    """Corners = index tips + thumbs, sorted around their centre (as 4 samples), then back to channels."""
    n.column()
    corners = ["l_tip", "r_tip", "r_thumb", "l_thumb"]
    as_samples, off = {}, {}
    for a, g, o in (("x", 1, 0), ("y", -1, 1)):
        col = n.math(f"corner_{a}", n.pick(f"corner_{a}_in", feats, [c + a for c in corners]), gain=g, postoff=o)
        mean = n.math(f"corner_{a}_mean", col, chanop="avg")
        as_samples[a] = n.rename(f"corner_{a}_col", n.node("shuffleCHOP", f"corner_{a}_swap", col, method="swap"), [a])
        rep = n.merge(f"corner_{a}_mean4", *[mean] * 4)
        away = n.math(f"corner_{a}_off", col, rep, chopop="sub", gain=ASPECT if a == "y" else 1)
        off[a] = n.node("shuffleCHOP", f"corner_{a}_off_swap", away, method="swap")
    n.column()
    turn = n.rename("corner_angle", n.node("functionCHOP", "corner_atan", off["y"], off["x"], func="atan2"), ["angle"])
    order = n.node("sortCHOP", "corner_sort", n.merge("corner_table", as_samples["x"], as_samples["y"], turn),
                   method="increasing", select="byname", names="angle")
    quad = {a: n.rename(f"quad_{a}", n.node("shuffleCHOP", f"quad_{a}_swap", n.pick(f"quad_{a}_in", order, [a]),
                                            method="swap"), [f"lens_c{i}{a}" for i in range(4)]) for a in "xy"}
    n.column()
    # area of a quad = half the cross product of its diagonals
    diag = {a: n.math(f"diag_{a}", n.pick(f"diag_{a}_to", quad[a], [f"lens_c2{a}", f"lens_c3{a}"], ["d1", "d2"]),
                      n.pick(f"diag_{a}_from", quad[a], [f"lens_c0{a}", f"lens_c1{a}"], ["d1", "d2"]), chopop="sub")
            for a in "xy"}
    cross = n.math("cross", diag["x"], n.pick("diag_y_flip", diag["y"], ["d2", "d1"]), chopop="mul")
    area = n.math("area", cross, chanop="sub", postop="pos", gain=0.5)
    big = n.logic("area_ok", n.math("area_over", area, postoff=-LENS_MIN_AREA), "pos")
    active = n.rename("out_lens", n.math("lens_on", big, both, chopop="mul"), ["lens_active"])
    names = [f"lens_c{i}{a}" for i in range(4) for a in "xy"]
    live = n.pick("lens_live", n.merge("lens_quad", quad["x"], quad["y"]), names)
    return [active, n.switch("out_corners", active, n.constant("lens_idle", **{k: 0.5 for k in names}), live)]


# ---------------------------------------------------------------- debug view

def debug_view(n, out):
    """Minimal check screen: the camera, a dot on each index fingertip, and the channel values."""
    n.column()
    comp = n.comp
    cam = n.node("selectTOP", "webcam", top=f"{MEDIAPIPE}/video")
    dim = n.node("levelTOP", "dim", cam, brightness1=0.45)
    layers = []
    for s, rgb in (("r", (1, 1, 1)), ("l", (1, 0.62, 0.25))):
        dot = n.node("circleTOP", f"dot_{s}", radiusunit="pixels", radiusx=9, radiusy=9, centerunit="fraction",
                     outputresolution="custom", resolutionw=W, resolutionh=H, fillcolorr=rgb[0], fillcolorg=rgb[1],
                     fillcolorb=rgb[2], bgalpha=0)
        expr(dot, centerx=f"op('out')['cursor_{s}_x'] - 0.5", centery=f"0.5 - op('out')['cursor_{s}_y']",
             fillalpha=f"0.35 + 0.65 * op('out')['cursor_{s}_down'] if op('out')['cursor_{s}_active'] else 0")
        layers.append(dot)
    table = n.node("choptoDAT", "values", chop=out.path, names=True)
    rows = n.node("transposeDAT", "values_rows", table)
    words = n.node("convertDAT", "values_text", rows, how="totext")
    label = n.node("textTOP", "readout", dat=words.path, outputresolution="custom", resolutionw=W, resolutionh=H,
                   fontsizex=13, alignx="left", aligny="top", position1=24, position2=-20, bgalpha=0, fontcolorr=0.9,
                   fontcolorg=0.9, fontcolorb=0.9)
    n.column()
    stack = n.node("compositeTOP", "comp", label, *layers, dim, operand="over", outputresolution="custom",
                   resolutionw=W, resolutionh=H)
    finish(comp, stack, "hands", n.col + 1, 0, viewer=False)


def build(camera=False):
    """camera=True also loads the plugin's MediaPipe component if this project has none (turns the webcam on)."""
    comp = container("cvs_hands")
    comp.nodeX, comp.nodeY = 0, 0
    comp.appendCustomPage("Hands").appendMomentary("Reset", label="Reset Pose")    # back to centre, upright, zoom 1
    mediapipe(camera)
    n = Net(comp)
    raw = measure(n, hand_source(n))
    feats, slices = smooth(n, raw)
    n.column()
    raw, mover, holding, turning = grab(n, raw, feats)
    parts = move(n, mover, holding, turning)
    cursor_outs, down = cursors(n, raw, feats, slices)
    control_outs, both = controls(n, raw, feats, down)
    lens_outs = lens(n, feats, both)
    n.column()
    every = n.merge("contract", *parts, *cursor_outs, *control_outs, *lens_outs)
    out = n.node("nullCHOP", "out", n.pick("contract_order", every, CONTRACT))
    missing = [c for c in CONTRACT if out[c] is None]
    if missing:
        issues.append(f"missing contract channels: {missing}")
    debug_view(n, out)
    return out


if __name__ in ("__main__", "<run_path>"):
    build()
