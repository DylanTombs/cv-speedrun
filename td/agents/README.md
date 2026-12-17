# TouchDesigner agent prompts

Paste one prompt into each new Claude Code session, opened in `/Users/dylantombs/cv-speedrun`.
Every prompt points to `00-shared-brief.md` for the hands contract, rules and gotchas.

| order | prompt | builds | depends on |
|---|---|---|---|
| 1 | `01-hands.md` | `/project1/cvs_hands/out` from the MediaPipe plugin | none |
| 1 | `02-particles-tree.md` | GPU particle Christmas tree, hands as the mouse | stand-in until 01 lands |
| 1 | `03-attractor.md` | Lorenz attractor you hold | stand-in until 01 lands |
| 1 | `04-lens.md` | two-hand effect window | stand-in until 01 lands |
| 1 | `05-depth-cloud.md` | point cloud from your clip | your clip; stand-in until 01 lands |
| 2 | `06-show.md` | one project, keys 1–4 / E / R | 01–05 merged |

Tips:
- **Testing:** test one agent's effect in TouchDesigner at a time. They share one screen and one
  camera.
- **Branches:** each agent works on its own branch (`td/<name>`), so they don't overwrite each other.
