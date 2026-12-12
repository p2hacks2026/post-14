"""USB Webカメラから最新フレームだけを保持し続けるスレッド。

カメラは設定した fps で映像を送り続けるので、読むのが遅いと古いフレームが溜まる。
専用スレッドで read() を回し続け、判定側は常に最新の1枚を取りに来る。
カメラが抜けたり開けなかったりしたら、間隔を空けて開き直す。
"""
from __future__ import annotations

import glob
import logging
import sys
import threading
import time

import cv2
import numpy as np

log = logging.getLogger(__name__)


IS_MAC = sys.platform == "darwin"


def resolve_device(device: str) -> str | int:
    if IS_MAC:
        # Mac はカメラ番号で開く（"auto" なら 0 = 内蔵カメラ。USBカメラは 1 などを指定）
        return 0 if device == "auto" else int(device)
    if device != "auto":
        return device
    candidates = sorted(glob.glob("/dev/v4l/by-id/*-video-index0"))
    if candidates:
        return candidates[0]
    return "/dev/video0"


class Camera:
    def __init__(self, device: str, width: int, height: int, fps: int):
        self.device = device
        self.width, self.height, self.fps = width, height, fps
        self._lock = threading.Lock()
        self._frame: np.ndarray | None = None
        self._frame_time = 0.0
        self._seq = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="camera", daemon=True)

    def start(self) -> "Camera":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=3)

    def latest(self) -> tuple[np.ndarray | None, float, int]:
        """(フレーム, 取得時刻, 通し番号) を返す。フレームは共有しないようコピーしない代わりに読み取り専用で扱うこと。"""
        with self._lock:
            return self._frame, self._frame_time, self._seq

    def _open(self) -> cv2.VideoCapture | None:
        dev = resolve_device(self.device)
        cap = cv2.VideoCapture(dev, cv2.CAP_AVFOUNDATION if IS_MAC else cv2.CAP_V4L2)
        if not cap.isOpened():
            cap.release()
            log.warning("カメラを開けませんでした: %s", dev)
            return None
        if not IS_MAC:
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        cap.set(cv2.CAP_PROP_FPS, self.fps)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        log.info("カメラを開きました: %s (%dx%d)", dev, w, h)
        return cap

    def _run(self) -> None:
        backoff = 1.0
        while not self._stop.is_set():
            cap = self._open()
            if cap is None:
                self._stop.wait(backoff)
                backoff = min(backoff * 2, 30)
                continue
            backoff = 1.0
            failures = 0
            while not self._stop.is_set():
                ok, frame = cap.read()
                if not ok or frame is None:
                    failures += 1
                    if failures >= 30:
                        log.warning("フレームが取れないのでカメラを開き直します")
                        break
                    time.sleep(0.05)
                    continue
                failures = 0
                frame.setflags(write=False)
                with self._lock:
                    self._frame = frame
                    self._frame_time = time.time()
                    self._seq += 1
            cap.release()
