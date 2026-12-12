"""点数の付け方のテスト。"""
import numpy as np

from helpers import SCORE, face, textured
from smile_album.selection.scoring import score_frame


def test_score_prefers_more_smiling_people():
    img = textured()
    one_big = score_frame(img, [face(0.95)], SCORE)
    two = score_frame(img, [face(0.6), face(0.6, x0=0.6)], SCORE)
    two_one_serious = score_frame(img, [face(0.95), face(0.1, x0=0.6)], SCORE)
    assert two.score > one_big.score
    assert two_one_serious.people == 1
    assert abs(two_one_serious.score - one_big.score) < 1e-6


def test_score_none_without_smile_and_small_faces_ignored():
    img = textured()
    assert score_frame(img, [face(0.2)], SCORE) is None
    assert score_frame(img, [face(0.9, size=0.03)], SCORE) is None


def test_score_penalties():
    img = textured()
    base = score_frame(img, [face(0.8)], SCORE).score
    blink = score_frame(img, [face(0.8, blink=0.9)], SCORE).score
    flat = np.full((720, 1280, 3), 128, np.uint8)
    blur = score_frame(flat, [face(0.8)], SCORE).score
    edge = score_frame(img, [face(0.8, x0=0.0)], SCORE).score
    assert blink < base and blur < base and edge < base


class FakeExpr:
    def __init__(self, happy):
        self.happy = happy

    def predict(self, frame, pts):
        return {"happy": self.happy}


def test_quality_prefers_eyes_and_happy_over_mouth_corner():
    img = textured()
    pts = np.zeros((478, 2), np.float32) + 0.4
    pts[468], pts[473], pts[1], pts[61], pts[291] = (0.42, 0.35), (0.38, 0.35), (0.4, 0.4), (0.38, 0.45), (0.42, 0.45)
    natural = face(0.75, eye=0.57, jaw=0.05); natural.points = pts
    fake = face(0.95, eye=0.47, jaw=0.0); fake.points = pts
    s_nat = score_frame(img, [natural], SCORE, FakeExpr(1.0))
    s_fake = score_frame(img, [fake], SCORE, FakeExpr(0.9))
    assert s_nat.score > s_fake.score
    # 口の開きは上限付き：大きく開けても加点は jaw_cap まで
    wide = face(0.75, eye=0.57, jaw=0.9); wide.points = pts
    capped = face(0.75, eye=0.57, jaw=0.15); capped.points = pts
    assert abs(score_frame(img, [wide], SCORE, FakeExpr(1.0)).score
               - score_frame(img, [capped], SCORE, FakeExpr(1.0)).score) < 1e-6
    # 人数が最優先：質が最低の2人でも、質が最高の1人に勝つ
    best_one = face(0.9, eye=0.7, jaw=0.15); best_one.points = pts
    s1 = score_frame(img, [best_one], SCORE, FakeExpr(1.0))
    s2 = score_frame(img, [face(0.5), face(0.5, x0=0.6)], SCORE, FakeExpr(0.0))
    assert s2.score > s1.score
