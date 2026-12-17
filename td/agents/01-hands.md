# Agent 01: hands as nodes (build this first)

> **Done, merged 2026-12-17.** Kept for reference; don't run it again.

Read `/Users/dylantombs/cv-speedrun/td/agents/00-shared-brief.md` first.

**Goal:** build `/project1/cvs_hands`: the MediaPipe plugin's hand channels turned into the hands
contract at `/project1/cvs_hands/out`, using CHOP nodes only.

**Own:** `td/build_hands.py` (new). You may delete `td/callbacks/hands_mp.py` once your version
works. Branch: `td/hands`.

**Start from:** the plugin itself.
1. Open `/Users/dylantombs/cv-speedrun/third_party/mediapipe-td/MediaPipe TouchDesigner.toe`. Do this after asking Dylan, because it turns the camera on.
2. Look at how its `hand_tracking` example reads the MediaPipe component's output.
3. Copy the same wiring into `/project1/cvs_hands`.
4. Use the plugin's own channels where they exist rather than recalculating them:
   - `Closed_Fist` and `Open_Palm` scores for the grab and release;
   - `pinch_midpoint:distance` for pinching;
   - `h1h2:distance` between the hands;
   - "Lockhandedness" for stable left and right.
5. Use the MIT-licensed project
   https://github.com/AthanasiaNicolaou/touchdesigner-hand-tracking-effects as a reference for
   plugin wiring in a recent build. Ask before cloning it.

**Behaviour to reproduce** (spec: `td/callbacks/hands_mp.py`, `cvspeedrun/demos/manipulate.py`,
`cvspeedrun/demos/controls.py`):
- **Roles:** the right hand moves things and the left hand does the controls. A single hand moves.
  Check whether the plugin's labels and coordinates are mirrored for a raw webcam and correct it, so
  that when Dylan raises his right hand, the right cursor follows it.
- **Cursors:** index tip → `cursor_*` (smoothed with a Filter node; One Euro if available). Pinch is
  the plugin's pinch distance, normalised by hand size, with hysteresis: press below 0.30, release
  above 0.45 (Trigger or Logic node). Speed comes from a Slope node.
- **Grab:**
  - `move_holding` is on while the right hand is open; a fist (plugin `Closed_Fist`, or finger curl)
    lets go.
  - While held, add the hand's movement to `td_x`/`td_y`, using clutch re-anchoring: no jump when
    grabbing again.
  - Pulling toward the camera (palm size growing) zooms, with a dead zone of about 6%, and a gentle
    gain.
  - Twisting the wrist rolls (`td_rz`, gain 1.3) and turning the palm yaws (`td_ry`, gain 1.4), with
    a 5° dead zone.
  - On release, a fast flick keeps gliding and decays (factor 0.93 per frame); a gentle release stops
    dead.
  - **No movement at all without hands:** no idle spin and no drift.
- **Controls (left hand):**
  - `control_spread` = finger spread, mapped 0.6–1.6 → 0..1.
  - `control_dial` = wrist twist ±60° → -1..1.
  - `control_taps` = count of pinches.
- **Lens:** with both hands present, the 4 corners are the index tips and thumbs, smoothed and sorted
  around their centre. `lens_active` is on only if the window's area is more than about 600 px².

**Deliver:**
- `build()` creates the component and a small on-screen debug view: dots for both cursors plus the
  channel values, in the minimal style.
- Dylan tests with his hands, and you tune smoothing and dead zones until it feels steady: no
  jitter when still, and no lag on fast moves.
- Report the final channel list, so the other agents can switch from their stand-ins.
