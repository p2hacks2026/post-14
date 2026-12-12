"""一定時間（既定3分）の枠のベスト選択。

最初の笑顔候補が出た時点から window_sec の枠を始め、その間の暫定ベストを1枚だけ持つ。
枠が終わったら確定して pending/ に写真・サムネイル・メタデータを置く。
メタデータ(.json)は最後に書くので、uploader は .json があるものだけを完成品として扱える。

暫定ベストは candidate/ にも書き出しておき、プロセスが再起動しても引き継ぐ。
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from ..fsutil import atomic_write_bytes, atomic_write_json
from .scoring import FrameScore

log = logging.getLogger(__name__)

# 暫定ベストを candidate/ に書き出す最短間隔（秒）。スコア更新が続いてもSDカードを酷使しない
FLUSH_INTERVAL = 2.0


@dataclass
class Best:
    frame: np.ndarray | None   # まだディスクに書いていない最新ベスト（書いたら None にしない：再書き込み用に保持）
    score: FrameScore
    taken_at: float


class BestShotSelector:
    def __init__(self, data_dir: str | Path, window_sec: float = 180,
                 thumb_size: int = 400, jpeg_quality: int = 90, clock=time.time):
        self.data_dir = Path(data_dir)
        self.candidate_dir = self.data_dir / "candidate"
        self.pending_dir = self.data_dir / "pending"
        self.candidate_dir.mkdir(parents=True, exist_ok=True)
        self.pending_dir.mkdir(parents=True, exist_ok=True)
        self.window_sec = window_sec
        self.thumb_size = thumb_size
        self.jpeg_quality = jpeg_quality
        self.clock = clock

        self.window_start: float | None = None
        self.best: Best | None = None
        self.candidates = 0  # この枠で候補になった（笑顔の人がいた）フレーム数
        self._dirty = False
        self._last_flush = 0.0
        self._restore()

    # ---- 外から呼ぶ ----
    def offer(self, frame: np.ndarray, score: FrameScore | None, taken_at: float | None = None) -> bool:
        """候補を渡す。暫定ベストを更新したら True。"""
        if score is None:
            return False
        now = self.clock()
        if self.window_start is None:
            self.window_start = now
            self.candidates = 0
            log.info("新しい枠を開始しました")
        self.candidates += 1
        if self.best is None or score.score > self.best.score.score:
            self.best = Best(frame=frame.copy(), score=score, taken_at=taken_at or now)
            self._dirty = True
            log.info("暫定ベスト更新: score=%.3f people=%d", score.score, score.people)
            return True
        return False

    def tick(self) -> Path | None:
        """定期的に呼ぶ。枠が終わっていれば確定して pending のメタデータのパスを返す。"""
        now = self.clock()
        if self._dirty and now - self._last_flush >= FLUSH_INTERVAL:
            self._flush_candidate()
        if self.window_start is not None and now - self.window_start >= self.window_sec:
            return self.finalize()
        return None

    def finalize(self) -> Path | None:
        """今の暫定ベストを確定して pending/ に置く。"""
        best = self.best
        candidates = self.candidates
        self.window_start = None
        self.best = None
        self.candidates = 0
        self._dirty = False
        if best is None:
            self._clear_candidate()
            return None
        frame = best.frame if best.frame is not None else self._load_candidate_image()
        if frame is None:
            log.warning("暫定ベストの画像が見つからないので確定できませんでした")
            self._clear_candidate()
            return None

        dt = datetime.fromtimestamp(best.taken_at).astimezone()
        name = f"{dt:%Y%m%d_%H%M%S}_p{best.score.people}_s{min(999, int(round(best.score.score * 100))):03d}"
        key = f"{dt:%Y/%m/%d}/{name}.jpg"
        photo = self.pending_dir / f"{name}.jpg"
        thumb = self.pending_dir / f"{name}.thumb.jpg"
        meta = self.pending_dir / f"{name}.json"

        atomic_write_bytes(photo, self._encode(frame))
        atomic_write_bytes(thumb, self._encode(self._make_thumb(frame)))
        h, w = frame.shape[:2]
        atomic_write_json(meta, {
            "key": key,
            "takenAt": dt.isoformat(timespec="seconds"),
            "people": best.score.people,
            "faces": best.score.faces,
            "score": round(best.score.score, 3),
            "smile": round(best.score.mean_smile, 3),
            "quality": round(best.score.mean_quality, 3),
            "candidates": candidates,
            "facesDetail": best.score.details,
            "width": w,
            "height": h,
        })
        self._clear_candidate()
        log.info("確定しました: %s（候補 %d フレームから選択）", key, candidates)
        return meta

    def close(self) -> None:
        """終了時：暫定ベストを書き出しておき、次の起動で引き継ぐ。"""
        if self._dirty:
            self._flush_candidate()

    # ---- 内部 ----
    def _encode(self, img: np.ndarray) -> bytes:
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality])
        if not ok:
            raise RuntimeError("JPEGエンコードに失敗しました")
        return buf.tobytes()

    def _make_thumb(self, img: np.ndarray) -> np.ndarray:
        h, w = img.shape[:2]
        scale = self.thumb_size / max(h, w)
        if scale >= 1:
            return img
        return cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    def _flush_candidate(self) -> None:
        if self.best is None or self.best.frame is None:
            return
        atomic_write_bytes(self.candidate_dir / "candidate.jpg", self._encode(self.best.frame))
        s = self.best.score
        atomic_write_json(self.candidate_dir / "candidate.json", {
            "windowStart": self.window_start,
            "takenAt": self.best.taken_at,
            "score": s.score, "people": s.people, "faces": s.faces, "meanSmile": s.mean_smile,
        })
        self._dirty = False
        self._last_flush = self.clock()

    def _clear_candidate(self) -> None:
        for p in ("candidate.json", "candidate.jpg"):
            (self.candidate_dir / p).unlink(missing_ok=True)

    def _load_candidate_image(self) -> np.ndarray | None:
        p = self.candidate_dir / "candidate.jpg"
        return cv2.imread(str(p)) if p.exists() else None

    def _restore(self) -> None:
        meta = self.candidate_dir / "candidate.json"
        if not meta.exists() or not (self.candidate_dir / "candidate.jpg").exists():
            self._clear_candidate()
            return
        try:
            m = json.loads(meta.read_text())
            self.window_start = float(m["windowStart"])
            self.best = Best(frame=None, taken_at=float(m["takenAt"]), score=FrameScore(
                score=float(m["score"]), people=int(m["people"]), faces=int(m["faces"]),
                mean_smile=float(m["meanSmile"])))
            log.info("前回の暫定ベストを引き継ぎました (score=%.3f)", self.best.score.score)
        except Exception:
            log.exception("candidate の読み込みに失敗したので破棄します")
            self.window_start = None
            self.best = None
            self._clear_candidate()
