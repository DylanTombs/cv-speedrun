"""Constants. Colours are BGR (OpenCV order)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"

# name -> (url, approx size for the download message)
MODELS = {
    "hand": ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task", "8 MB"),
    "depth": ("https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx", "64 MB"),
}

WINDOW = "CV Speedrun"
CAMERA_INDEX = 0
CAM_W, CAM_H = 1280, 720

WHITE = (255, 255, 255)
SOFT = (210, 210, 210)
INK = (18, 14, 12)
BONE = (205, 205, 205)
ACCENT = (40, 120, 255)      # warm orange (BGR)
GOLD = (70, 185, 235)        # wireframe lines

MONO_FONTS = ["/System/Library/Fonts/SFNSMono.ttf", "/System/Library/Fonts/Menlo.ttc"]
SANS_FONTS = ["/System/Library/Fonts/SFNS.ttf", "/System/Library/Fonts/Helvetica.ttc"]

DEPTH_INPUT = 256           # MiDaS small input size
DETECT_SCORE = 0.4
