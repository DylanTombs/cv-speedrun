# Agent 05: depth point cloud from a video

Read `/Users/dylantombs/cv-speedrun/td/agents/00-shared-brief.md` first.

**Goal:** turn a video Dylan supplies into a 3D point cloud: colour from the video, height from its
depth video. Hands rotate, zoom and burst it. Build it with POPs, the GPU, at high density.

**Own:** `td/build_depth.py` (rewrite it), anything under `td/depth/`. You may delete
`td/callbacks/cloud.py` when done. Branch: `td/depth`.

**Start from:**
- `/Applications/TouchDesigner.app/Contents/Resources/tfs/Samples/Learn/OPSnippets/Snippets/POP/lookuptexturePOP.tox`, which samples a video's colour and depth onto points;
- `pointgeneratorPOP`, for the grid;
- `/Applications/TouchDesigner.app/Contents/Resources/tfs/Samples/Palette/POPs/pointRender.tox`, for rendering;
- `/Applications/TouchDesigner.app/Contents/Resources/tfs/Samples/Palette/Techniques/kinectPointcloud.tox`, a ready-made depth-image-to-point-cloud network to adapt
  for the depth video.

**Inputs:**
- `videos/depth.mp4`, supplied by Dylan.
- `cache/depth_<stem>_depth.mp4`, a greyscale depth video made offline by
  `./run prepare depth`. That uses MiDaS on CoreML with temporal smoothing, and it stays a Python
  offline step. It is heavy, so ask Dylan before running it, and warn him that it takes minutes.
- If neither file exists yet, ask Dylan for the clip. Until then, test with any short video plus a
  generated gradient depth.

**Behaviour** (spec: `td/callbacks/cloud.py`):
- **Points:** displaced in z by depth, coloured by the video. Aim far denser than the old 160×90.
- **Right hand:** rotates and zooms the cloud.
- **Left hand:** `control_spread` sets the depth amount (0.6–4); a `control_taps` change bursts the
  points outward, and they settle back over about 1 s.
- **Look:** minimal readouts in the shared style.

**Deliver:** `build()` creates `/project1/cvs_depth` → `OUT`. Reuse the helpers in `td/build_tree.py`, and test
with `python3 td/bench/bench.py look td/build_depth.py`.
