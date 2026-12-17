# Agent 06: cleanup (start after 01–05 have merged)

Read `/Users/dylantombs/cv-speedrun/td/agents/00-shared-brief.md` first.

**Goal:** each effect runs on its own: build the hands, build one effect, film. No build-all script and no
switcher; Dylan dropped both as overkill, so don't bring them back.

**Own:** `td/snapshot.py`, `td/tdkit.py`, `README.md` (TouchDesigner section). Branch: `td/cleanup`.

**Tasks:**
1. Check that no effect still uses per-frame Python. Delete the remaining `td/callbacks/` files, and from
   `tdkit.py` the old hands, camera and switcher helpers (`hands`, `shared_camera`, `camera_feed`, `state`,
   `SHOW`, `every_frame`) once nothing uses them.
2. Delete `td/snapshot.py` if `td/bench/bench.py look` covers it.
3. Rewrite the README's TouchDesigner section: the two Textport lines per effect, and what each hand does.
4. Run `bench.py look` on every effect and report errors and fps.
