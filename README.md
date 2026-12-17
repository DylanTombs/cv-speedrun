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
./run osc          # stream smoothed hand gestures to other apps over OSC (port 7000)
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

## TouchDesigner

Live, hand-controlled effects built from TouchDesigner's own nodes and shaders. Each one runs on its own at 1280×720, 60 fps
(made with TouchDesigner 2025.33550 on macOS, the free Non-Commercial licence is enough).

1. Once: download [MediaPipe TouchDesigner](https://github.com/torinmb/mediapipe-touchdesigner) (v0.6.1) into `third_party/mediapipe-td/`.
2. Open its `MediaPipe TouchDesigner.toe` and choose your webcam.
3. In the Textport (Dialogs > Textport), build the hands, then one effect:

```python
import runpy; runpy.run_path('/path/to/cv-speedrun/td/build_hands.py')
runpy.run_path('/path/to/cv-speedrun/td/build_attractor.py')
```

| Script | Effect | Right hand | Left hand |
|---|---|---|---|
| `build_attractor.py` | Lorenz attractor in a 3D axis box | move, pull closer to zoom, twist and turn; a fist lets go | finger spread = chaos (rho), tilt = time speed, pinch = twin that starts 0.001 away |
| `build_lens.py` | window between your hands; **E** cycles acid, dither, glitch, neon | index finger and thumb are two corners | index finger and thumb are the other two |
| `build_tree.py` | particle Christmas tree | fingertip pushes the points, pinch bursts them, open hand moves, zooms and twists | finger spread builds it, pinch sends light up it |
| `build_depth.py` | a video as a 3D point cloud | move or twist to turn it, pull closer to zoom | finger spread = depth, pinch = burst |

- **Depth cloud:** put a clip at `videos/depth.mp4` and run `./run prepare depth` once. Until then it shows a test picture.
- **Settings:** custom parameters on each `/project1/cvs_<effect>`, e.g. `Webcam` brightness and `Points`. The tree can also
  record your hands and render the take at higher quality.
- **Rebuilding** replaces the previous version. Problems are printed and kept in a `build_report` DAT.
- **While filming**, keep the display awake: TouchDesigner slows down when the screen sleeps.
- **Testing without a camera:** `python3 td/bench/bench.py start`, then `python3 td/bench/bench.py look td/build_lens.py` feeds in
  fake hands, prints errors and fps, and saves pictures to `cache/td_bench/`.

`./run osc` is separate: it streams hand gestures over OSC (port 7000) for other apps. The effects above don't need it.

## Credits

Roboflow sports (MIT): football models and pitch layout. MiDaS (MIT). MediaPipe (Apache-2.0).
Hand tracking in TouchDesigner: [torinmb/mediapipe-touchdesigner](https://github.com/torinmb/mediapipe-touchdesigner) (MIT).
Two-hand manipulation inspired by the Handle Bar metaphor (Song et al., CHI 2012).
