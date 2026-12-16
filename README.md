# CV Speedrun

Three quick computer-vision demos in one window: football analysis, video depth, and hand-controlled effects.

| Key | Demo | Source |
|---|---|---|
| 1 | **Football**: player / goalkeeper / referee / ball detection, ByteTrack IDs, team colours, pitch radar | `videos/football.mp4` |
| 2 | **Depth**: flicker-free monocular depth with a sweeping split view | `videos/depth.mp4` |
| 3 | **Hands**: a lens between both hands (5 effects), then a Lorenz attractor you hold and control | webcam |

## Run

```bash
./run              # first run creates .venv (Python 3.13) and installs requirements.txt
./run prepare      # process the clips in videos/ once (results go to cache/)
./run osc          # stream smoothed hand gestures to TouchDesigner over OSC (port 7000)
```

Keys: `1-3` demo, `v` view, `space` pause / next stage, `e` lens effect, `h` hide text, `f` fullscreen, `q` quit.

## Models

MediaPipe hand landmarker and MiDaS small download automatically into `models/`.
The football models come from [roboflow/sports](https://github.com/roboflow/sports) (see its `examples/soccer/setup.sh`):
put `football-player-detection.pt`, `football-ball-detection.pt` and `football-pitch-detection.pt` in `models/`.

## Hands demo

- **Lens**: frame a quad with both thumbs and index fingers; `e` cycles acid / dither / glitch / neon / depth contours.
- **Lorenz attractor**: right hand moves it (pull toward camera to zoom, twist to roll, fist lets go);
  left hand controls it (finger spread = rho / chaos, dial = time speed, pinch = butterfly-effect twin trail).

## TouchDesigner (OSC)

`./run osc` sends the attractor's gestures every frame as one OSC bundle to `127.0.0.1:7000`
(`--port`, `--host`, `--no-preview`). Add an **OSC In CHOP** on that port; each address becomes a channel:
`/move/holding x y zoom rx ry rz spin` (right hand), `/control/active spread dial pinch tap` (left hand), `/hand/count`.

## Credits

Roboflow sports (MIT): football models and pitch layout. MiDaS (MIT). MediaPipe (Apache-2.0).
Two-hand manipulation inspired by the Handle Bar metaphor (Song et al., CHI 2012).
