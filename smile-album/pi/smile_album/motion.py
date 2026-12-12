"""動き検知。縮小グレースケールを移動平均の背景と比べる。"""
from __future__ import annotations

import cv2
import numpy as np


class MotionGate:
    def __init__(self, pixel_threshold: int = 25, ratio_threshold: float = 0.01,
                 background_alpha: float = 0.05, size: tuple[int, int] = (160, 90)):
        self.pixel_threshold = pixel_threshold
        self.ratio_threshold = ratio_threshold
        self.alpha = background_alpha
        self.size = size
        self._bg: np.ndarray | None = None
        self.last_ratio = 0.0

    def update(self, frame_bgr: np.ndarray) -> bool:
        small = cv2.resize(frame_bgr, self.size, interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        if self._bg is None:
            self._bg = gray.astype(np.float32)
            self.last_ratio = 0.0
            return False
        diff = cv2.absdiff(gray, cv2.convertScaleAbs(self._bg))
        changed = np.count_nonzero(diff > self.pixel_threshold)
        self.last_ratio = changed / diff.size
        cv2.accumulateWeighted(gray, self._bg, self.alpha)
        return bool(self.last_ratio > self.ratio_threshold)
