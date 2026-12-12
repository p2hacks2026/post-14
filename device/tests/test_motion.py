"""動き検知のテスト。"""
import cv2
import numpy as np

from smile_album.vision.motion import MotionGate


def test_motion_gate():
    g = MotionGate()
    still = np.full((360, 640, 3), 100, np.uint8)
    assert g.update(still) is False
    assert g.update(still) is False
    moved = still.copy()
    cv2.rectangle(moved, (100, 100), (300, 300), (255, 255, 255), -1)
    assert g.update(moved) is True
