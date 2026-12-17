# Shared brief for every TouchDesigner agent (read this first)

Project: `/Users/dylantombs/cv-speedrun`, a "visual computing speedrun" reel. The live effects move to
**TouchDesigner (build 2025.33550, Non-Commercial, macOS)**, built from **native nodes only**.

## The rule: TouchDesigner nodes, not Python
- No per-frame Python. Do not use Script CHOP/SOP/TOP callbacks or Execute DATs to calculate
  positions or gestures. Use CHOPs (Math, Filter, Lag, Logic, Trigger, Speed, Hold, Expression,
  Select, Merge), POPs (TouchDesigner's GPU particles), SOPs, GLSL TOP/MAT/POP and TOPs.
- Python is allowed only to build the network (a `build()` script run once from the Textport) and for
  small event callbacks such as key presses.
- The old Python versions in `td/callbacks/*.py` and `cvspeedrun/demos/*.py` show the behaviour and
  tuning to reproduce. Treat them as a spec, not code to call.

## Hands: the MediaPipe TouchDesigner plugin
- The plugin is in `third_party/mediapipe-td/` (v0.6.1, MIT). `MediaPipe TouchDesigner.toe` is its
  example project and `toxes/` holds the components (`MediaPipe.tox`, `hand_tracking.tox`).
- Hand channels look like `h1:index_finger_tip:x|y|z`, with x and y in 0..1 and y up. Each hand has
  21 joints, named as in MediaPipe.
- Other channels per hand:
  - `h1:Leftness`, `h1:Rightness`;
  - gesture scores such as `h1:Closed_Fist`, `h1:Open_Palm`, `h1:Pointing_Up`;
  - `h1:pinch_midpoint:x|y|z|rotation|distance` (index tip to thumb tip);
  - `h1h2:distance`.
- The "Lockhandedness" parameter keeps the Left hand in h1 and the Right in h2.
- Source of truth for these names: `td_scripts/hand_tracking2/hand_parser.py` in
  github.com/torinmb/mediapipe-touchdesigner.
- Every effect reads hands only from `/project1/cvs_hands/out`, using the names in the contract
  below. **It is built** (`td/build_hands.py`), so no stand-in is needed. Read it through a single
  `hands_in` Select CHOP.
- Don't call `tdkit.hands()`, `tdkit.camera_feed()` or `tdkit.shared_camera()`: they bring back the old
  Python hands, or open a second camera. The webcam picture is `/project1/MediaPipe/video`, already mirrored.

## Save time: use these, don't rediscover them
- **Test without clicking or a camera:** `python3 td/bench/bench.py start`, then
  `look td/build_<yours>.py`. It builds hands and your effect, feeds in fake hands, prints errors and fps,
  and saves `cache/td_bench/idle.png` and `hands.png`. `run script.py` runs anything inside
  TouchDesigner; `stop` closes it. Your `build()` must accept `viewer=False` and return `OUT`.
- **Copy from `td/build_tree.py`:** `glsl_pop()` (GLSL POP with custom attributes), `uniforms()` (CHOP
  values into shaders), `draw()` (soft additive points) and `particles()` (feedback loop). 900k points
  hold 60 fps at 1280×720.
- **Copy from `td/build_hands.py`:** the `Net` class, for CHOP networks.
- **Read a `.tox` as text:** copy it to a temp folder and run
  `/Applications/TouchDesigner.app/Contents/MacOS/toeexpand file.tox`. It exits 1 even when it works.
  Grep the few nodes you need; a whole snippet is thousands of files.
- **Parameter names:** print `[p.name for p in o.pars()]` through `bench.py run` instead of guessing.

## Start from proven work, don't invent
Others' reels look good because they tweak proven networks, so do the same:
1. Find the closest existing example.
2. Load it into your container (`parent.loadTox(path)`), or rebuild its nodes in your build script.
3. Get it running.
4. Change it one step at a time, looking at the result after each change.

Sources on this Mac (free, made by Derivative for this build, no download needed):
- **POP snippets:** 106 small example networks in `/Applications/TouchDesigner.app/Contents/Resources/tfs/Samples/Learn/OPSnippets/Snippets/POP/`, also in TouchDesigner under
  Help → OP Snippets → POP. For example: `particlePOP`, `forcePOP`, `forceradialPOP`, `noisePOP`,
  `fieldPOP`, `proximityPOP`, `trailPOP`, `feedbackPOP`, `pointfileinPOP`, `pointgeneratorPOP`,
  `lookuptexturePOP` and `glslPOP`.
- **Palette:** `/Applications/TouchDesigner.app/Contents/Resources/tfs/Samples/Palette/POPs/pointRender.tox` (a polished point renderer) and
  `/Applications/TouchDesigner.app/Contents/Resources/tfs/Samples/Palette/Tools/particlesGpu.tox`.
- **Hand tracking:** the MediaPipe plugin's own components in `/Users/dylantombs/cv-speedrun/third_party/mediapipe-td/toxes/` (`MediaPipe.tox`,
  `hand_tracking.tox`) and its example project `/Users/dylantombs/cv-speedrun/third_party/mediapipe-td/MediaPipe TouchDesigner.toe`.

Online projects: tell Dylan before downloading, and check the licence. If there is none, use it as a
visual reference only and don't copy its files. Projects that need an Nvidia GPU (Flex) won't run on
this Mac.

Tell Dylan which example you started from, so he can see what changed.

## Hands contract: `/project1/cvs_hands/out` (one sample, all channels always present)
Positions are mirrored like a selfie, so screen-left is the user's left.

| channel | meaning |
|---|---|
| `hand_count` | 0, 1 or 2 hands |
| `cursor_r_x`, `cursor_r_y` | right index fingertip, 0..1, y down (screen space) |
| `cursor_r_tx`, `cursor_r_ty` | the same in ortho units (16 × 9 view centred on 0, y up) |
| `cursor_r_active`, `cursor_r_down` | right hand present; pinching (the "mouse button") |
| `cursor_r_speed` | fingertip speed, ortho units per second |
| `cursor_l_*` | the same for the left hand |
| `move_holding` | right hand open and grabbing (a fist lets go) |
| `td_x`, `td_y`, `move_zoom` | held object position (ortho units) and zoom (1 = neutral; pull toward camera = bigger) |
| `td_rx`, `td_ry`, `td_rz` | held object rotation in degrees (twist = roll, palm turn = yaw; `td_rx` is always 0) |
| `control_active` | left hand present **and** right hand present (a lone left hand moves things instead) |
| `control_spread` | left finger spread, 0..1 (0.6 when inactive; live: together 0–0.15, relaxed about 0.4, wide 0.9). Pinching lowers it |
| `control_dial` | left wrist twist, -1..1 (±60°) |
| `control_pinch` | left hand pinching |
| `control_taps` | counter that goes up by 1 on each left pinch |
| `lens_active` | both hands present, forming a window |
| `lens_c0x` … `lens_c3y` | the window corners (both index tips and both thumbs), 0..1, y down |

## Containers and files you own
- Build into your own container `/project1/cvs_<name>`, ending in a Null TOP called `OUT` at 1280×720.
- Only edit the files your prompt lists. Do not edit `td/tdkit.py` or any other agent's files.
  Copy a helper into your own file if you need it.
- Work on your own git branch, `td/<name>`, ideally in a git worktree, because other agents are
  working in the same repo at the same time.

## TouchDesigner 2025.33550 gotchas already hit
- `td.ParMode` does not exist. Set expression mode with `p.mode = type(p.mode).EXPRESSION`.
- `runpy.run_path` sets `__name__` to `"<run_path>"`, so guard scripts with
  `if __name__ in ("__main__", "<run_path>"):`.
- Only one Video Device In TOP can open a camera at a time. A second one errors with "Device is
  already in use". With the plugin, the camera belongs to the MediaPipe component, so reuse its
  video output and don't open the camera again.
- The Mac lists an iPhone (Continuity Camera) as a camera. Always choose "FaceTime HD Camera".
- The Non-Commercial licence caps resolution at 1280×1280, so work at 1280×720.
- Storing state on the cooking operator (`fetch`/`store`) caused cook-dependency loops.
- A Switch CHOP cooks only the chosen input, so Hold, Count and Trigger nodes on the other branch miss
  events. Blend with Math nodes instead.
- A Feedback CHOP updates only inside a loop. To detect a change, use a Slope CHOP.
- Dropped frames give multi-sample CHOPs (Logic, Trigger, Hold, Filter). Keep the newest sample with a
  Trim CHOP set to `relative="cur"`.
- Nodes cook only when something reads them. A CHOP Execute DAT with no callbacks keeps one cooking.
- A Record CHOP is tied to the looping 600-frame timeline; use a Trail CHOP with `growlength`.
- A Circle TOP with high `softness` is almost transparent, so points drawn with it vanish; use
  `td/tree/dot.glsl`.
- Reading pixels back (`sample`, `numpyArray`) every frame roughly halves the fps. Don't measure that way.
- The plugin swaps Left and Right on the mirrored webcam; `cvs_hands` already corrects it.
- Text TOP can't load Helvetica Neue in this build; Helvetica (with a Light weight) works.
- A pure black additive ribbon still leaves specks. Give hidden geometry zero width instead.
- To read a GPU value (e.g. for a readout), use a POP to CHOP with `downloadtype="nextframe"`: no frame-rate cost.
- Killing TouchDesigner while the plugin is loaded can leave `TouchDesigner Web Render` helpers holding the
  camera. Check with `pgrep -fl "TouchDesigner Web Render"`.

## Look
- Minimal and professional, like a matplotlib or physics-paper figure. Use a thin, light title and,
  where useful, a small parameter list on the left plus `+ KEY: value` readouts on the right.
- No sci-fi scanner overlays, no rainbow fingers, and no neon or yellow UI chrome. Colour belongs in
  the effect itself, not the interface.
- It is filmed for short-form reels, so it should read instantly on a phone.

## Working with Dylan (the user)
- **Camera:** allowed for testing (since 2026-12-17). Say when it goes on and close it afterwards. Use
  `build_hands.build(camera=True)`, always with "FaceTime HD Camera". Get it right with fake hands first,
  then do one live session with on-screen prompts, log the channels and tune from the log.
- **Seeing the result:** use `td/bench/bench.py` and look at the saved images.
- **Rendering:** Dylan renders his own takes.
- **Heavy work:** warn before anything heavy (large downloads, long GPU or CPU jobs). A past run
  nearly crashed the Mac.
- **Downloads:** ask before downloading anything.
- **Git:** commit only when Dylan asks. Use conventional commits (`feat: …`, `fix: …`). Never add a
  Claude co-author or attribution line. Don't push unless asked.
- **Communication:** tell Dylan what you're about to build before building it. Keep messages short and
  plain.
- **Sharing the screen:** other agents may be using TouchDesigner too. Ask Dylan before opening,
  closing or rebuilding the shared project, and only touch your own container.
