# Agent 04: two-hand lens

Read `/Users/dylantombs/cv-speedrun/td/agents/00-shared-brief.md` first.

**Goal:** both hands form a window (index tips plus thumbs), and inside it the webcam is shown through
a colourful effect. It is already mostly nodes: a GLSL TOP using `td/shaders/lens.glsl`. Make it
fully node-driven and make it look great.

**Own:** `td/build_lens.py`, `td/shaders/lens.glsl`, anything under `td/lens/`. Branch: `td/lens`.

**Behaviour** (spec: `cvspeedrun/demos/lens.py`):
- The window corners come from `lens_c0x`…`lens_c3y`, and the effect shows only while `lens_active`
  is on.
- Outside the window, the plain dimmed webcam. Inside it, the effect, with a thin white outline.
- The effects, cycled with the E key: acid (posterised colour bands that flow over time), dither
  (Bayer), glitch (RGB split plus slice offsets) and neon edges. These colourful looks were requested
  explicitly; reference: colourful lens effects in viral hand-tracking reels.
- Expose the current effect as an input (a Constant CHOP channel `lens_effect` inside your
  container) so the show switcher can drive it.
- Use the MediaPipe component's video and never open a second camera.

**Deliver:**
- `build()` creates `/project1/cvs_lens` → `OUT`.
- Use a stand-in quad (a Constant CHOP) until the hands component exists.
