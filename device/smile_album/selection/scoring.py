"""1フレームの点数付け。

笑顔かどうかは口角（mouthSmile）がしきい値以上かで決める。
点数は、笑顔の人数を最優先し、同じ人数なら「笑顔の質」で比べる。
笑顔の質 = 目を細める(eyeSquint) + 表情認識モデルの happy + 口の開き(jawOpen, 上限付き)
口角の値そのものは質に入れない（大げさに口角を引いただけの顔が勝たないようにするため）。
最後に目つぶり・ブレ・見切れを減点する。笑顔の人が1人もいなければ None。
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

from ..vision.face import Face


@dataclass
class FrameScore:
    score: float
    people: int          # 笑顔の人数
    faces: int           # 写っている（数えた）顔の数
    mean_smile: float    # 笑顔の人たちの口角の平均（記録用）
    mean_quality: float = 0.0  # 笑顔の人たちの「笑顔の質」の平均
    details: list[dict] = field(default_factory=list)


def face_sharpness(frame_bgr: np.ndarray, face: Face) -> float:
    h, w = frame_bgr.shape[:2]
    x0, y0 = int(face.x0 * w), int(face.y0 * h)
    x1, y1 = int(face.x1 * w), int(face.y1 * h)
    if x1 - x0 < 8 or y1 - y0 < 8:
        return 0.0
    crop = frame_bgr[y0:y1, x0:x1]
    gray = cv2.cvtColor(cv2.resize(crop, (128, 128), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def is_on_edge(face: Face, margin: float) -> bool:
    return face.x0 <= margin or face.y0 <= margin or face.x1 >= 1 - margin or face.y1 >= 1 - margin


def happy_prob(frame_bgr: np.ndarray, face: Face, expression) -> float | None:
    """表情認識モデルの happy の確率。モデルが無い・位置合わせできないときは None。"""
    if expression is None:
        return None
    h, w = frame_bgr.shape[:2]
    pts = face.five_points(w, h)
    if pts is None:
        return None
    return expression.predict(frame_bgr, pts)["happy"]


def smile_quality(face: Face, happy: float | None, cfg: dict) -> tuple[float, dict]:
    d = face.blendshapes
    eye = (d.get("eyeSquintLeft", 0.0) + d.get("eyeSquintRight", 0.0)) / 2
    jaw = min(d.get("jawOpen", 0.0), cfg["jaw_cap"])
    # 表情認識が使えないときは口角で代用する
    h = happy if happy is not None else face.smile
    q = cfg["eye_weight"] * eye + cfg["happy_weight"] * h + cfg["jaw_weight"] * jaw
    return q, {"eyeSquint": round(eye, 3), "happy": round(h, 3), "jawOpen": round(jaw, 3)}


def score_frame(frame_bgr: np.ndarray, faces: list[Face], cfg: dict, expression=None) -> FrameScore | None:
    s = cfg
    counted = [f for f in faces if f.height >= s["min_face_ratio"]]
    smiling = [f for f in counted if f.smile >= s["smile_threshold"]]
    if not smiling:
        return None

    qualities = []
    details = []
    penalty = 0.0
    for f in smiling:
        q, qd = smile_quality(f, happy_prob(frame_bgr, f, expression), s)
        qualities.append(q)
        sharp = face_sharpness(frame_bgr, f)
        blinking = f.blink >= s["blink_threshold"]
        blurred = sharp < s["sharpness_threshold"]
        edge = is_on_edge(f, s["edge_margin"])
        if blinking:
            penalty += s["blink_penalty"]
        if blurred:
            penalty += s["blur_penalty"]
        if edge:
            penalty += s["edge_penalty"]
        details.append({"smile": round(f.smile, 3), "blink": round(f.blink, 3), **qd,
                        "quality": round(q, 3), "sharpness": round(sharp, 1), "edge": edge})

    mean_q = sum(qualities) / len(qualities)
    score = len(smiling) * s["people_weight"] + mean_q - penalty
    return FrameScore(score=score, people=len(smiling), faces=len(counted),
                      mean_smile=sum(f.smile for f in smiling) / len(smiling),
                      mean_quality=mean_q, details=details)
