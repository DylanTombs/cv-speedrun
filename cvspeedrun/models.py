"""Downloads model files on first use."""
import urllib.request
from pathlib import Path

from . import config as C


def ensure(name: str) -> Path:
    url, size = C.MODELS[name]
    path = C.MODELS_DIR / url.rsplit("/", 1)[-1]
    if path.exists():
        return path
    C.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    print(f"Downloading {name} model (~{size}, first run only)…")
    try:
        urllib.request.urlretrieve(url, tmp)
        tmp.rename(path)
    except Exception as err:  # network / HTTP / disk
        tmp.unlink(missing_ok=True)
        raise SystemExit(f"Couldn't download the {name} model ({err}). Check your connection and retry.")
    return path
