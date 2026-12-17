# Agent 06: show switcher and integration (start after 01–05 have merged)

Read `/Users/dylantombs/cv-speedrun/td/agents/00-shared-brief.md` first.

**Goal:** one TouchDesigner project that runs every effect, switched with keys, ready to film.

**Own:** `td/build_all.py`, `td/snapshot.py`, `td/tdkit.py`, `README.md` (TouchDesigner section).
Branch: `td/show`.

**Already true after 01 and 02:** `build_tree.py` has its own Record / Render buttons and `movie` output, so match
them for key R. `tdkit.hands()` and `td/callbacks/hands_mp.py` are the old hands: remove them, and have
`build_all.py` call `build_hands.build()` once, first.

**Tasks:**
1. Merge the agents' branches. Check that nothing still uses per-frame Python, and delete the
   remaining `td/callbacks/` files and the old OSC adapter.
2. `build_all.py`:
   - builds hands plus every effect;
   - creates a `cvs_show` container with a Switch TOP;
   - keys **1–4** pick the effect and **E** cycles the lens effect, using the existing
     `keys_callbacks` approach;
   - only the visible effect cooks (Cook or Bypass off for the others), so it holds 60 fps.
3. A save step that writes the finished project to `td/cv-speedrun.toe`, with the MediaPipe
   component as an external .tox, as the plugin README advises.
4. Update the snapshot diagnostics and the README so Dylan can open it and film.
5. Recording: add a Movie File Out option (key **R**) to record `OUT` to `cache/recordings/`.
