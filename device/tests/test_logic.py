"""カメラやモデルなしで動く部分のテスト。  python -m pytest tests"""
import json
import os
import stat
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from smile_album.config import DEFAULTS  # noqa: E402
from smile_album.face import Face  # noqa: E402
from smile_album.motion import MotionGate  # noqa: E402
from smile_album.scoring import score_frame  # noqa: E402
from smile_album.selector import BestShotSelector  # noqa: E402
from smile_album.state import State, StateMachine  # noqa: E402
from smile_album.uploader import Uploader  # noqa: E402

SCORE = DEFAULTS["score"]


def textured(h=720, w=1280):
    rng = np.random.default_rng(0)
    return rng.integers(0, 255, (h, w, 3), dtype=np.uint8)


def face(smile, blink=0.0, x0=0.3, y0=0.3, size=0.2, eye=0.0, jaw=0.0):
    bs = {"eyeSquintLeft": eye, "eyeSquintRight": eye, "jawOpen": jaw}
    return Face(x0, y0, x0 + size * 0.56, y0 + size, smile, blink, bs)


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


def test_motion_gate():
    g = MotionGate()
    still = np.full((360, 640, 3), 100, np.uint8)
    assert g.update(still) is False
    assert g.update(still) is False
    moved = still.copy()
    cv2.rectangle(moved, (100, 100), (300, 300), (255, 255, 255), -1)
    assert g.update(moved) is True


def test_state_machine():
    sm = StateMachine(idle_after_sec=30, lose_face_after_sec=5, now=0)
    assert sm.update(1, motion=False, faces=None) is State.IDLE
    assert sm.update(2, motion=True, faces=None) is State.DETECT
    assert sm.update(3, motion=False, faces=0) is State.DETECT
    assert sm.update(4, motion=False, faces=2) is State.TRACK
    assert sm.update(8, motion=False, faces=0) is State.TRACK
    assert sm.update(9.5, motion=False, faces=0) is State.DETECT
    assert sm.update(20, motion=False, faces=0) is State.DETECT
    assert sm.update(40, motion=False, faces=0) is State.IDLE


class Clock:
    def __init__(self):
        self.t = 1_765_500_000.0

    def __call__(self):
        return self.t


def test_selector_window_and_restore(tmp_path):
    clock = Clock()
    sel = BestShotSelector(tmp_path, window_sec=600, clock=clock)
    img = textured()
    assert sel.tick() is None
    s1 = score_frame(img, [face(0.7)], SCORE)
    s2 = score_frame(img, [face(0.7), face(0.7, x0=0.6)], SCORE)
    s_low = score_frame(img, [face(0.6)], SCORE)
    assert sel.offer(img, s1, clock.t)
    clock.t += 100
    assert sel.offer(img, s2, clock.t)
    clock.t += 10
    assert not sel.offer(img, s_low, clock.t)
    sel.tick()  # candidate に書き出される
    assert (tmp_path / "candidate" / "candidate.jpg").exists()

    # 再起動しても引き継ぐ
    sel2 = BestShotSelector(tmp_path, window_sec=600, clock=clock)
    assert sel2.best is not None and sel2.best.score.people == 2
    clock.t += 500
    meta = sel2.tick()
    assert meta is not None
    m = json.loads(meta.read_text())
    assert m["people"] == 2
    assert (tmp_path / "pending" / f"{meta.stem}.jpg").exists()
    thumb = cv2.imread(str(tmp_path / "pending" / f"{meta.stem}.thumb.jpg"))
    assert max(thumb.shape[:2]) == 400
    assert not (tmp_path / "candidate" / "candidate.jpg").exists()
    # 枠が終わった後は新しい枠
    assert sel2.window_start is None


def make_fake_rclone(tmp_path, fail=False):
    """rclone copyto SRC REMOTE/DEST を、ローカルフォルダへのコピーで真似る。"""
    remote_dir = tmp_path / "remote"
    script = tmp_path / "fake_rclone"
    script.write_text(f"""#!/usr/bin/env python3
import shutil, sys, os
if {fail!r}:
    sys.stderr.write("network down"); sys.exit(1)
src, dest = sys.argv[2], sys.argv[3]
path = os.path.join({str(remote_dir)!r}, dest.split(":", 1)[1])
os.makedirs(os.path.dirname(path), exist_ok=True)
shutil.copy(src, path)
""")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script, remote_dir


def test_uploader_success_and_retry(tmp_path):
    data = tmp_path / "data"
    clock = Clock()
    sel = BestShotSelector(data, window_sec=1, clock=clock)
    img = textured()
    sel.offer(img, score_frame(img, [face(0.8)], SCORE), clock.t)
    clock.t += 2
    meta = sel.tick()
    key = json.loads(meta.read_text())["key"]

    # 失敗時は pending に残る
    (tmp_path / "bad").mkdir()
    bad, _ = make_fake_rclone(tmp_path / "bad", fail=True)
    up = Uploader(data, "r2:smile-album", rclone=str(bad))
    assert up.process_once() == 0
    assert meta.exists()

    good, remote = make_fake_rclone(tmp_path)
    up = Uploader(data, "r2:smile-album", rclone=str(good))
    assert up.process_once() == 1
    assert (remote / "smile-album" / "photos" / key).exists()
    assert (remote / "smile-album" / "thumbs" / key).exists()
    idx = json.loads((remote / "smile-album" / "index.json").read_text())
    assert [e["key"] for e in idx] == [key]
    assert not meta.exists()
    assert list((data / "uploaded").rglob("*.jpg"))

    # 2枚目は新しい順で先頭に
    clock.t += 700
    sel.offer(img, score_frame(img, [face(0.9)], SCORE), clock.t)
    clock.t += 2
    sel.tick()
    assert up.process_once() == 1
    idx = json.loads((remote / "smile-album" / "index.json").read_text())
    assert len(idx) == 2 and idx[0]["takenAt"] > idx[1]["takenAt"]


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
