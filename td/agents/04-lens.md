# Agent 04: two-hand lens

Read `/Users/dylantombs/cv-speedrun/td/agents/00-shared-brief.md` first.

**Goal:** both hands form a window (index tips plus thumbs), and inside it the webcam is shown through
a colourful effect. It is already mostly nodes: a GLSL TOP using `td/shaders/lens.glsl`. Make it
fully node-driven and make it look great.

**Own:** `td/build_lens.py`, `td/shaders/lens.glsl`, anything under `td/lens/`. Branch: `td/lens`.

**Start from:** the existing shader, `td/shaders/lens.glsl`, which already works.

For the look and feel, use https://github.com/hydroflower/glitch-portal as a visual reference. It
is a glitch window between the thumbs and index fingers, built with the MediaPipe plugin. Read its
`glitch_portal_setup.py` to see how it reads the plugin's channels and masks the window. It has no
licence, so learn from it and don't copy it.

**Behaviour** (spec: `cvspeedrun/demos/lens.py`):
- The window corners come from `lens_c0x`…`lens_c3y`, and the effect shows only while `lens_active`
  is on.
- Outside the window, the plain dimmed webcam. Inside it, the effect, with a thin white outline.
- The effects, cycled with the E key: acid (posterised colour bands that flow over time), dither
  (Bayer), glitch (RGB split plus slice offsets) and neon edges. These colourful looks were requested
  explicitly; reference: colourful lens effects in viral hand-tracking reels.
- Expose the current effect as an input (a Constant CHOP channel `lens_effect` inside your
  container) and cycle it with a Keyboard In DAT (E) there. There is
  no show switcher: each effect runs on its own.
- Use the MediaPipe component's video and never open a second camera.

**Deliver:**
- `build()` creates `/project1/cvs_lens` → `OUT`.
- The fake hands in `python3 td/bench/bench.py look td/build_lens.py` already form a window. There is no webcam
  picture there, so give the shader a test image when `/project1/MediaPipe` is missing.
