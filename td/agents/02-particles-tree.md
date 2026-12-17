# Agent 02: particle tree (Gather-style, GPU particles)

> **Done, merged 2026-12-17.** Kept for reference; don't run it again.

Read `/Users/dylantombs/cv-speedrun/td/agents/00-shared-brief.md` first.

**Goal:** a dense, beautiful Christmas-tree particle scene for a Christmas / New Year's Eve reel,
built with **POPs** (TouchDesigner's GPU particles) at the scale of https://gather.be-of-dao.com:
hundreds of thousands of fine points, not a few thousand big dots. Dylan's hands act like the mouse
on that site.

**Own:** `td/build_tree.py` (rewrite it), anything under `td/tree/`. You may delete
`td/callbacks/tree.py` and `td/callbacks/snow.py` when done. Branch: `td/tree`.

**Before building:**
1. Ask Dylan for his reference images or clips. He's gathering them: the Gather look, a tree he
   likes, and a short recording of what the mouse does on Gather. Study the site yourself too, in the
   browser if you have it, for particle density, size, colour and how the points react to the
   cursor.
2. Ask whether this must react live while filming, or can be rendered afterwards
   (Movie File Out, frame by frame, at higher quality).
3. Tell him your plan before building.

**Start from** (assemble these; don't invent the particle system):
- **Tree shape:** a free low-poly tree model (.obj, CC0, e.g. from Poly Pizza or Kenney; ask before
  downloading). Turn it into dense points, following the "POPs: Point Cloud from 3D model" recipe
  (File In POP → points → Noise POP; https://lab.arts.ac.uk/books/touchdesigner/page/pops-point-cloud-from-3d-model).
  `pointfileinPOP` and `pointgeneratorPOP` snippets show the point generation. Alternatively, build
  a spiral cone of points with nodes if that looks better.
- **Hand-as-mouse push and swirl:** the `forceradialPOP`, `forcePOP`, `fieldPOP` and `noisePOP`
  snippets in `/Applications/TouchDesigner.app/Contents/Resources/tfs/Samples/Learn/OPSnippets/Snippets/POP/`. Drive the force's centre from `cursor_r_tx`/`cursor_r_ty`, and let points
  spring back to their rest positions (`feedbackPOP` or the Particle POP with a target attraction).
- **Snow and flow:** curl noise, as in
  https://github.com/AtsuyaTsuchida/curl-noise-from-scratch-touchdesigner (POPs, saved on macOS
  with build 2025.33230). It has no licence, so follow the technique and don't copy the file.
- **Rendering:** `/Applications/TouchDesigner.app/Contents/Resources/tfs/Samples/Palette/POPs/pointRender.tox` for fine, soft, glowing points, plus a Bloom TOP.
- **Free example files** (Patreon, free; ask Dylan): Parse/Error's "Introduction to POPs" Paris 2025
  files (particle system, proximity, trails):
  https://derivative.ca/community-post/asset/introduction-pops-example-files-touchdesigner-summer-event-paris-2025/72388
- **Paid shortcut, only if Dylan wants it:** Anya Maryina's mouse-interactive particles .toe (about
  €10), https://anyamaryina.gumroad.com/l/interactiveparticles_mouse. Swap its mouse for the
  fingertip.

**The look:**
- A decorated tree, not plain white:
  - deep green needles;
  - a spiral garland of warm-gold twinkling lights;
  - red, gold and icy-blue baubles;
  - a glowing five-point star;
  - soft snow.
- Glow from additive blending and bloom, without blowing out to white.
- It must look good with no hands in view. The old version sat as a single white spark, which Dylan
  disliked.

**Interaction** (from `/project1/cvs_hands/out`; use a mouse stand-in until it exists):
- `cursor_r_*` and `cursor_l_*` act like the mouse on Gather. Match the reference: likely the points
  get pushed or swirled near the fingertip and spring back.
- `cursor_*_down` (pinch) is the click.
- Keep the old story beats if they still fit the reference:
  - left-hand spread builds the tree up from the base;
  - a left pinch sends a light wave up the tree and the star flares.

**Deliver:**
- `build()` creates `/project1/cvs_tree` → `OUT`.
- It runs at 60 fps at 1280×720 on this Mac. Measure and report it.
