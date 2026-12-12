"""処理速度の計測（Pi で動くかの確認用）。

  python -m smile_album.tools.bench            # 30秒計測
  python -m smile_album.tools.bench --sec 60

カメラの前に1人以上座った状態で実行する。毎フレーム、TRACK 状態と同じ処理
（縮小 → Face Landmarker → 笑顔の人だけ表情認識 → 点数）を回して、
段階ごとの所要時間、1秒あたりの処理回数、CPU温度を表示する。
"""
from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

import cv2
import numpy as np

from ..config import load_config
from ..selection.scoring import score_frame
from ..vision.camera import Camera
from ..vision.expression import ExpressionClassifier
from ..vision.face import FaceAnalyzer


def cpu_temp() -> float | None:
    p = Path("/sys/class/thermal/thermal_zone0/temp")
    try:
        return int(p.read_text()) / 1000
    except Exception:
        return None


def stats(xs: list[float]) -> str:
    if not xs:
        return "-"
    a = np.array(xs) * 1000
    return f"平均 {a.mean():6.1f}ms  95%点 {np.percentile(a, 95):6.1f}ms"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--sec", type=float, default=30)
    args = ap.parse_args()
    cfg = load_config(args.config)
    d = cfg["detect"]
    size = (d["analysis_width"], d["analysis_height"])

    cam = Camera(cfg["camera"]["device"], cfg["camera"]["width"], cfg["camera"]["height"],
                 cfg["camera"]["fps"]).start()
    analyzer = FaceAnalyzer(cfg["paths"]["model"], d["max_faces"])
    ep = cfg["paths"]["expression_model"]
    expression = ExpressionClassifier(ep) if os.path.exists(ep) else None

    t_resize, t_landmark, t_score, t_total = [], [], [], []
    faces_seen, smiling_seen = [], []
    temps = []
    last_seq = -1
    print(f"{args.sec:.0f}秒計測します（判定サイズ {size[0]}x{size[1]}、表情認識 {'あり' if expression else 'なし'}）")
    t_end = time.time() + args.sec
    t_start = time.time()
    try:
        while time.time() < t_end:
            frame, _, seq = cam.latest()
            if frame is None or seq == last_seq:
                time.sleep(0.002)
                continue
            last_seq = seq
            t0 = time.perf_counter()
            small = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
            t1 = time.perf_counter()
            faces = analyzer.analyze(small)
            t2 = time.perf_counter()
            sc = score_frame(frame, faces, cfg["score"], expression) if faces else None
            t3 = time.perf_counter()
            t_resize.append(t1 - t0); t_landmark.append(t2 - t1)
            t_score.append(t3 - t2); t_total.append(t3 - t0)
            faces_seen.append(len(faces)); smiling_seen.append(sc.people if sc else 0)
            if len(t_total) % 30 == 0:
                tc = cpu_temp()
                if tc:
                    temps.append(tc)
                print(f"  {len(t_total):5d}フレーム  直近 {1 / np.mean(t_total[-30:]):5.1f}回/秒"
                      + (f"  CPU {tc:.1f}℃" if tc else ""), flush=True)
    finally:
        cam.stop()
        analyzer.close()

    elapsed = time.time() - t_start
    print("\n==== 結果 ====")
    print(f"処理したフレーム   {len(t_total)} 枚 / {elapsed:.0f}秒 = {len(t_total) / elapsed:.1f} 回/秒（カメラ待ち含む）")
    print(f"縮小               {stats(t_resize)}")
    print(f"顔と表情(MediaPipe) {stats(t_landmark)}")
    print(f"点数(表情認識含む)  {stats(t_score)}")
    print(f"1フレーム合計      {stats(t_total)}  → 最大 {1 / np.mean(t_total):.1f} 回/秒")
    print(f"顔の数の平均 {np.mean(faces_seen):.2f}、笑顔の人数の平均 {np.mean(smiling_seen):.2f}")
    if temps:
        print(f"CPU温度 最初 {temps[0]:.1f}℃ → 最後 {temps[-1]:.1f}℃（最高 {max(temps):.1f}℃）")


if __name__ == "__main__":
    main()
