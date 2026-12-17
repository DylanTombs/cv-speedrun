"""Fake hands for testing without the camera: the same JSON the MediaPipe plugin sends (selfie view, palm to camera).

    fake.text = message(hand("Right", .7, .6, roll=20), hand("Left", .3, .6, pinch=True))
Put it in a Text DAT, point /project1/cvs_hands/mp_hands at that DAT, and send a new message every frame: an
unchanged text is not an update. x and y are 0..1 with y down; a hand counts after about 12 frames.
"""
import json, math, random
def hand(side, cx, cy, size=.16, roll=0, yaw=0, spread=.5, pinch=False, fist=False, jitter=0):
    m = 1 if side == 'Right' else -1          # right hand in a mirror: thumb and index on screen-left
    reach = .55 if fist else 1.0
    lat = .35 + .9 * spread
    mcp = [(-.30, .95), (-.08, 1.0), (.12, .95), (.30, .85)]
    pts = [(0, 0, 0)] + [(-.25 - .13 * k * lat, .25 + .22 * k, 0) for k in range(4)]
    for (x, y), dx in zip(mcp, (-.35, -.08, .18, .5)):
        for k in range(4):
            f = k / 3
            L = (.95 * f) if not fist else (-.35 * f)
            pts.append((x + dx * lat * f * (0 if fist else 1), y + L, 0))
    if pinch:
        ix, iy, _ = pts[8]; pts[4] = (ix + .08, iy - .08, 0)
    if fist: pts[4] = (-.1, .6, 0)
    cr, sr, cw, sw = math.cos(math.radians(roll)), math.sin(math.radians(roll)), math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    out = []
    for x, y, z in pts:
        x *= m
        x, z = x * cw, x * sw                 # TD ry = +yaw (MediaPipe z points away)
        x, y = x * cr + y * sr, -x * sr + y * cr   # + = clockwise on screen
        j = lambda: random.gauss(0, jitter)
        out.append(dict(x=cx + x * size + j(), y=cy - y * size * 1280 / 720 + j(), z=z * size + j()))
    return side, out, 'Closed_Fist' if fist else 'Open_Palm'
N = [0]
def message(*hands):
    N[0] += 1
    return json.dumps(dict(n=N[0], gestureResults=dict(landmarks=[h[1] for h in hands],
        handedness=[[dict(categoryName={'Left': 'Right', 'Right': 'Left'}[h[0]], score=.97)] for h in hands],
        gestures=[[dict(categoryName=h[2], score=.8)] for h in hands]), resolution=dict(width=1280, height=720)))
