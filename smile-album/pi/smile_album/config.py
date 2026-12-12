"""設定ファイル（TOML）の読み込み。"""
from __future__ import annotations

import tomllib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULTS: dict = {
    "camera": {"device": "auto", "width": 1280, "height": 720, "fps": 30},
    "paths": {"data_dir": "data", "model": "models/face_landmarker.task",
              "expression_model": "models/fer_mobilefacenet.onnx"},
    "detect": {
        "analysis_width": 640, "analysis_height": 360, "max_faces": 6,
        "idle_interval": 0.5, "detect_interval": 0.4, "track_interval": 0.1,
        "idle_after_sec": 30, "lose_face_after_sec": 5,
    },
    "motion": {"pixel_threshold": 25, "ratio_threshold": 0.01, "background_alpha": 0.05},
    "score": {
        "smile_threshold": 0.5, "blink_threshold": 0.6, "blink_penalty": 0.3,
        "min_face_ratio": 0.08, "sharpness_threshold": 60.0, "blur_penalty": 0.3,
        "edge_margin": 0.01, "edge_penalty": 0.2,
        "people_weight": 3.0, "eye_weight": 1.0, "happy_weight": 1.0,
        "jaw_weight": 2.0, "jaw_cap": 0.15,
    },
    "album": {"window_sec": 600, "thumb_size": 400, "jpeg_quality": 90},
    "upload": {"remote": "r2:smile-album", "interval_sec": 30, "keep_uploaded_days": 7},
}


def load_config(path: str | Path | None = None) -> dict:
    cfg = {k: dict(v) for k, v in DEFAULTS.items()}
    p = Path(path) if path else BASE_DIR / "config.toml"
    if p.exists():
        with open(p, "rb") as f:
            user = tomllib.load(f)
        for section, values in user.items():
            cfg.setdefault(section, {}).update(values)
    for key in ("data_dir", "model", "expression_model"):
        q = Path(cfg["paths"][key]).expanduser()
        cfg["paths"][key] = str(q if q.is_absolute() else BASE_DIR / q)
    return cfg
