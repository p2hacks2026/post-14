"""一定時間ごとにベストの1枚を選ぶ処理のテスト。"""
import json

import cv2

from helpers import SCORE, Clock, face, textured
from smile_album.selection.scoring import score_frame
from smile_album.selection.selector import BestShotSelector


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
