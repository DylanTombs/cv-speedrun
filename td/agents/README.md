# TouchDesigner agent prompts

Paste one prompt into each new Claude Code session, opened in `/Users/dylantombs/cv-speedrun`.
Every prompt points to `00-shared-brief.md` for the hands contract, rules and gotchas.

| order | prompt | builds | depends on |
|---|---|---|---|
| done | `01-hands.md` | `/project1/cvs_hands/out` from the MediaPipe plugin | none |
| done | `02-particles-tree.md` | GPU particle Christmas tree, hands as the mouse | none |
| done | `03-attractor.md` | Lorenz attractor you hold | none |
| done | `04-lens.md` | two-hand effect window | none |
| built | `05-depth-cloud.md` | point cloud from your clip | your clip, then `./run prepare depth` |
| done | `06-show.md` | cleanup: old Python hands, README | 01–05 merged |

Tips:
- **Testing without a camera:** `python3 td/bench/bench.py` builds an effect with fake hands and saves pictures.
- **Testing:** test one agent's effect in TouchDesigner at a time. They share one screen and one
  camera.
- **Branches:** each agent works on its own branch (`td/<name>`), so they don't overwrite each other.
