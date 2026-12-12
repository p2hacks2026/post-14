"""OpenCV Zoo の表情認識モデル（MobileFaceNet, 7クラス）。

顔の画像そのものを見て angry / disgust / fearful / happy / neutral / sad / surprised の確率を出す。
入力は5点で位置合わせした 112x112 の顔（OpenCV Zoo の実装と同じ前処理）。
"""
from __future__ import annotations

import cv2
import numpy as np

LABELS = ["angry", "disgust", "fearful", "happy", "neutral", "sad", "surprised"]

# 112x112 の顔で、5点（左目, 右目, 鼻先, 左口角, 右口角）が来るべき位置
STD_POINTS = np.array([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
                       [41.5493, 92.3655], [70.7299, 92.2041]])


def similarity_transform(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """回転・拡大・平行移動だけの変換を最小二乗で求めて 2x3 行列で返す。"""
    a = []
    b = []
    for (x, y), (u, v) in zip(src, dst):
        a.append([x, -y, 1, 0]); b.append(u)
        a.append([y, x, 0, 1]); b.append(v)
    s, r, tx, ty = np.linalg.lstsq(np.array(a), np.array(b), rcond=None)[0]
    return np.array([[s, -r, tx], [r, s, ty]], dtype=np.float64)


class ExpressionClassifier:
    def __init__(self, model_path: str):
        self.net = cv2.dnn.readNet(model_path)

    def align(self, frame_bgr: np.ndarray, five_points: np.ndarray) -> np.ndarray:
        m = similarity_transform(five_points, STD_POINTS)
        return cv2.warpAffine(frame_bgr, m, (112, 112))

    def predict(self, frame_bgr: np.ndarray, five_points: np.ndarray) -> dict[str, float]:
        face = self.align(frame_bgr, five_points)
        rgb = cv2.cvtColor(face, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        rgb = (rgb - 0.5) / 0.5
        self.net.setInput(cv2.dnn.blobFromImage(rgb), "data")
        logits = self.net.forward(["label"])[0][0]
        e = np.exp(logits - logits.max())
        probs = e / e.sum()
        return {k: float(v) for k, v in zip(LABELS, probs)}
