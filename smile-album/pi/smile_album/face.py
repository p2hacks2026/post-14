"""MediaPipe Face Landmarker で顔ごとの笑顔・目つぶりの値と顔の位置を取る。"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class Face:
    # 正規化座標（0〜1）の顔の枠
    x0: float
    y0: float
    x1: float
    y1: float
    smile: float
    blink: float
    # 52種類のブレンドシェイプ全部（名前 → 0〜1）
    blendshapes: dict = field(default_factory=dict)
    # 478点のランドマーク（正規化座標、shape=(478, 2)）
    points: np.ndarray | None = None

    def five_points(self, width: int, height: int) -> np.ndarray | None:
        """表情認識の位置合わせ用の5点（画像の左の目, 右の目, 鼻先, 左の口角, 右の口角）をピクセル座標で返す。"""
        p = self.points
        if p is None or len(p) < 478:
            return None
        eye_a, eye_b = p[468], p[473]          # 虹彩の中心
        mouth_a, mouth_b = p[61], p[291]       # 口角
        eyes = sorted([eye_a, eye_b], key=lambda q: q[0])
        mouth = sorted([mouth_a, mouth_b], key=lambda q: q[0])
        pts = np.array([eyes[0], eyes[1], p[1], mouth[0], mouth[1]], dtype=np.float64)
        return pts * np.array([width, height])

    @property
    def height(self) -> float:
        return self.y1 - self.y0


class FaceAnalyzer:
    def __init__(self, model_path: str, max_faces: int = 6):
        import mediapipe as mp

        self._mp = mp
        vision = mp.tasks.vision
        options = vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=model_path),
            running_mode=vision.RunningMode.VIDEO,
            num_faces=max_faces,
            output_face_blendshapes=True,
        )
        self._landmarker = vision.FaceLandmarker.create_from_options(options)
        self._t0 = time.monotonic()
        self._last_ts = -1

    def close(self) -> None:
        self._landmarker.close()

    def analyze(self, small_bgr: np.ndarray) -> list[Face]:
        rgb = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2RGB)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        # VIDEO モードはタイムスタンプが単調増加でないといけない
        ts = int((time.monotonic() - self._t0) * 1000)
        if ts <= self._last_ts:
            ts = self._last_ts + 1
        self._last_ts = ts
        result = self._landmarker.detect_for_video(image, ts)

        faces: list[Face] = []
        for landmarks, blendshapes in zip(result.face_landmarks, result.face_blendshapes):
            xs = [p.x for p in landmarks]
            ys = [p.y for p in landmarks]
            d = {c.category_name: c.score for c in blendshapes}
            faces.append(Face(
                x0=max(0.0, min(xs)), y0=max(0.0, min(ys)),
                x1=min(1.0, max(xs)), y1=min(1.0, max(ys)),
                smile=(d.get("mouthSmileLeft", 0.0) + d.get("mouthSmileRight", 0.0)) / 2,
                blink=(d.get("eyeBlinkLeft", 0.0) + d.get("eyeBlinkRight", 0.0)) / 2,
                blendshapes=d,
                points=np.array([(p.x, p.y) for p in landmarks], dtype=np.float32),
            ))
        return faces
