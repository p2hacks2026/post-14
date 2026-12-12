"""判定プロセスの本体。

  python -m smile_album.detector            # 常駐
  python -m smile_album.detector --debug    # 1秒ごとに状態とスコアを表示（しきい値調整用）
  python -m smile_album.detector --debug --window 60   # 枠を60秒にして確定まで試す
"""
from __future__ import annotations

import argparse
import json
import logging
import signal
import time

import cv2

import os

from .config import load_config
from .selection.scoring import score_frame
from .selection.selector import BestShotSelector
from .state import State, StateMachine
from .vision.camera import Camera
from .vision.expression import ExpressionClassifier
from .vision.face import FaceAnalyzer
from .vision.motion import MotionGate

log = logging.getLogger("smile_album")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", help="設定ファイル（省略時は config.toml）")
    ap.add_argument("--debug", action="store_true", help="1秒ごとに状態を表示")
    ap.add_argument("--window", type=float, help="枠の長さ（秒）を一時的に上書き")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = load_config(args.config)
    d, a = cfg["detect"], cfg["album"]
    window = args.window if args.window else a["window_sec"]

    stop = {"flag": False}

    def _stop(*_):
        stop["flag"] = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    cam = Camera(cfg["camera"]["device"], cfg["camera"]["width"], cfg["camera"]["height"],
                 cfg["camera"]["fps"]).start()
    gate = MotionGate(**cfg["motion"])
    analyzer = FaceAnalyzer(cfg["paths"]["model"], d["max_faces"])
    expr_path = cfg["paths"]["expression_model"]
    if os.path.exists(expr_path):
        expression = ExpressionClassifier(expr_path)
    else:
        expression = None
        log.warning("表情認識モデルが無いので口角で代用します: %s", expr_path)
    selector = BestShotSelector(cfg["paths"]["data_dir"], window, a["thumb_size"], a["jpeg_quality"])
    sm = StateMachine(d["idle_after_sec"], d["lose_face_after_sec"], time.time())
    intervals = {State.IDLE: d["idle_interval"], State.DETECT: d["detect_interval"],
                 State.TRACK: d["track_interval"]}
    size = (d["analysis_width"], d["analysis_height"])

    log.info("開始しました（枠 %.0f 秒）", window)
    # 5分ごとに、各状態にいた時間と判定したフレーム数をログに書く（あとで集計するため）
    stats = {"IDLE": 0.0, "DETECT": 0.0, "TRACK": 0.0, "analyzed": 0, "smiling": 0}
    stats_last = time.monotonic()
    stats_flush = time.monotonic()
    last_seq = -1
    last_debug = 0.0
    loops = 0
    last_faces = []
    last_score = None
    try:
        while not stop["flag"]:
            started = time.monotonic()
            frame, frame_time, seq = cam.latest()
            if frame is None or seq == last_seq:
                selector.tick()
                time.sleep(0.02)
                continue
            last_seq = seq

            small = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
            motion = gate.update(small)
            faces_n = None
            last_score = None
            now_m = time.monotonic()
            stats[sm.state.value] += now_m - stats_last
            stats_last = now_m
            if now_m - stats_flush >= 300:
                log.info("統計 %s", json.dumps({k: (round(v, 1) if isinstance(v, float) else v) for k, v in stats.items()}))
                stats = {"IDLE": 0.0, "DETECT": 0.0, "TRACK": 0.0, "analyzed": 0, "smiling": 0}
                stats_flush = now_m
            if sm.state in (State.DETECT, State.TRACK):
                faces = analyzer.analyze(small)
                stats["analyzed"] += 1
                faces_n = len(faces)
                last_faces = faces
                if faces:
                    last_score = score_frame(frame, faces, cfg["score"], expression)
                    if last_score:
                        stats["smiling"] += 1
                    selector.offer(frame, last_score, frame_time)
            else:
                last_faces = []
            state = sm.update(time.time(), motion, faces_n)
            selector.tick()
            loops += 1

            if args.debug and time.time() - last_debug >= 1.0:
                elapsed = time.time() - last_debug if last_debug else 1.0
                last_debug = time.time()
                if last_score:
                    fs = " | ".join(f"smile={x['smile']:.2f} eye={x['eyeSquint']:.2f} happy={x['happy']:.2f} "
                                    f"jaw={x['jawOpen']:.2f} q={x['quality']:.2f} blink={x['blink']:.2f}"
                                    for x in last_score.details)
                else:
                    fs = " | ".join(f"smile={f.smile:.2f} blink={f.blink:.2f} h={f.height:.2f}"
                                    for f in last_faces)
                sc = (f"score={last_score.score:.2f} people={last_score.people}"
                      if last_score else "score=-")
                best = f"best={selector.best.score.score:.2f}" if selector.best else "best=-"
                print(f"[{state.value:6}] loop={loops / elapsed:4.1f}/s motion={gate.last_ratio:.3f} "
                      f"faces={len(last_faces)} {sc} {best} {fs}", flush=True)
                loops = 0

            wait = intervals[state] - (time.monotonic() - started)
            if wait > 0:
                time.sleep(wait)
    finally:
        log.info("終了します")
        selector.close()
        analyzer.close()
        cam.stop()


if __name__ == "__main__":
    main()
