# Agent 03: Lorenz attractor you hold

Read `/Users/dylantombs/cv-speedrun/td/agents/00-shared-brief.md` first.

**Goal:** rebuild the Lorenz attractor in TouchDesigner nodes, with the same behaviour as before but
nothing calculated in Python each frame.

**Own:** `td/build_attractor.py` (rewrite it), anything under `td/attractor/`. You may delete
`td/callbacks/lorenz.py` when done. Branch: `td/attractor`.

**Start from:** these snippets in `/Applications/TouchDesigner.app/Contents/Resources/tfs/Samples/Learn/OPSnippets/Snippets/POP/`:
- `feedbackPOP`: a point that integrates its own position each frame;
- `trailPOP`: a trail of past positions;
- `glslPOP`: the RK4 step for the Lorenz system.

Render with `/Applications/TouchDesigner.app/Contents/Resources/tfs/Samples/Palette/POPs/pointRender.tox`, or as a line, for a fine, clean trail.

**Behaviour** (spec: `td/callbacks/lorenz.py`, `cvspeedrun/demos/attractor.py`,
`cvspeedrun/demos/hands_demo.py`):
- **The system:** the Lorenz system with σ=10, β=8/3, and ρ in the range 12–38. Below about 24.74
  it collapses into a stable spiral, which is the point of the demo.
- **Integration:** integrate on the GPU, for example a GLSL POP or a feedback TOP that stores the
  trail. Use RK4 and about 10 steps per frame.
- **Trail:** about 6000 points, coloured along its length.
- **Twin:** a second trail starting 1e-3 away, which visibly diverges after about 4–6 s. Show the
  divergence as a `+ Δ: value` readout. The twin fades after about 15 s.
- **Frame:** the attractor sits in a thin 3D axis box with grid lines and ticks, like a matplotlib
  3D plot. The box edge turns orange while held. This is the "minimal but professional" reference
  Dylan liked.
- **Right hand:** grab and move (`td_x`/`td_y`), pull toward the camera to zoom (`move_zoom`),
  twist to roll and turn the palm to yaw (`td_rx`/`td_ry`/`td_rz`). A fist lets go.
- **Left hand:**
  - `control_spread` → ρ;
  - `control_dial` → time speed 0–3×;
  - a `control_taps` change spawns the twin.
- **Readouts:**
  - a thin title on top;
  - on the left, the parameters σ, ρ, β and dt;
  - on the right, `+ KEY: value` lines.
- **Background:** dimmed webcam. Use the MediaPipe component's video and never open a second camera.

**Deliver:**
- `build()` creates `/project1/cvs_attractor` → `OUT` at 60 fps.
- Start from `td/build_tree.py`: its feedback loop, GLSL POP helpers and point drawing are what you need.
- Test with `python3 td/bench/bench.py look td/build_attractor.py`.
