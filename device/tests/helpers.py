"""テストで使う共通の部品（カメラやモデルなしで顔・映像・時計を用意する）。"""
import numpy as np

from smile_album.config import DEFAULTS
from smile_album.vision.face import Face

SCORE = DEFAULTS["score"]


def textured(h=720, w=1280):
    """ブレ判定に引っかからない、模様のある画像。"""
    rng = np.random.default_rng(0)
    return rng.integers(0, 255, (h, w, 3), dtype=np.uint8)


def face(smile, blink=0.0, x0=0.3, y0=0.3, size=0.2, eye=0.0, jaw=0.0):
    bs = {"eyeSquintLeft": eye, "eyeSquintRight": eye, "jawOpen": jaw}
    return Face(x0, y0, x0 + size * 0.56, y0 + size, smile, blink, bs)


class Clock:
    """テストから進められる時計。"""

    def __init__(self):
        self.t = 1_765_500_000.0

    def __call__(self):
        return self.t
