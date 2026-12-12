"""笑顔判定のモデル比較ツール（Mac で画面を見ながら使う）。

  python -m smile_album.tools.compare

同じカメラ映像に対して、次の2つを同時に動かして値を並べて表示する。
  A. MediaPipe のブレンドシェイプ（口角・頬・目を細める・口の開き）
  B. OpenCV Zoo の表情認識モデル（顔の画像から happy の確率）

キーを押すと、そのとき自分がしている表情のタグを付けて記録する。
  1 = natural（自然な笑顔）   2 = fake（作り笑い）   3 = hand（手で口角を上げる）
  4 = neutral（真顔）         0 = タグなし（記録しない）   q = 終了

終了すると、タグごとの平均・最小・最大を表にして表示し、全データを data/compare_*.csv に保存する。
"""
from __future__ import annotations

import argparse
import csv
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from ..config import load_config
from ..vision.camera import Camera
from ..vision.expression import ExpressionClassifier
from ..vision.face import FaceAnalyzer

TAGS = {ord("1"): "natural", ord("2"): "fake", ord("3"): "hand", ord("4"): "neutral", ord("0"): None}
COLUMNS = ["mouthSmile", "cheekSquint", "eyeSquint", "jawOpen", "blink", "fer_happy"]


def metrics(face, fer: dict | None) -> dict[str, float]:
    d = face.blendshapes
    avg = lambda a, b: (d.get(a, 0.0) + d.get(b, 0.0)) / 2  # noqa: E731
    return {
        "mouthSmile": avg("mouthSmileLeft", "mouthSmileRight"),
        "cheekSquint": avg("cheekSquintLeft", "cheekSquintRight"),
        "eyeSquint": avg("eyeSquintLeft", "eyeSquintRight"),
        "jawOpen": d.get("jawOpen", 0.0),
        "blink": avg("eyeBlinkLeft", "eyeBlinkRight"),
        "fer_happy": fer["happy"] if fer else float("nan"),
    }


def draw(frame, faces, rows, tag, counts, fps):
    h, w = frame.shape[:2]
    for face, m, fer in zip(faces, rows["m"], rows["fer"]):
        x0, y0, x1, y1 = int(face.x0 * w), int(face.y0 * h), int(face.x1 * w), int(face.y1 * h)
        cv2.rectangle(frame, (x0, y0), (x1, y1), (0, 220, 255), 2)
        top = max(fer, key=fer.get) if fer else "-"
        lines = [
            f"A smile {m['mouthSmile']:.2f}  cheek {m['cheekSquint']:.2f}  eyeSq {m['eyeSquint']:.2f}",
            f"  jaw {m['jawOpen']:.2f}  blink {m['blink']:.2f}",
            f"B happy {m['fer_happy'] * 100:4.0f}%  top={top}",
        ]
        tw = max(cv2.getTextSize(t, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)[0][0] for t in lines)
        by = min(y1 + 6, h - 6 - 24 * len(lines))
        cv2.rectangle(frame, (x0, by), (x0 + tw + 12, by + 24 * len(lines) + 6), (0, 0, 0), -1)
        for i, t in enumerate(lines):
            y = by + 22 + i * 24
            cv2.putText(frame, t, (x0 + 6, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    header = (f"tag: {tag or '-'}   [1]natural [2]fake [3]hand [4]neutral [0]off [q]quit   "
              f"{fps:.1f}fps   " + " ".join(f"{k}:{v}" for k, v in counts.items()))
    cv2.rectangle(frame, (0, 0), (w, 34), (0, 0, 0), -1)
    color = (80, 255, 80) if tag else (200, 200, 200)
    cv2.putText(frame, header, (10, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 1, cv2.LINE_AA)


def summarize(records: list[dict]) -> str:
    out = []
    head = f"{'tag':8} {'n':>4} " + " ".join(f"{c:>17}" for c in COLUMNS)
    out.append(head)
    out.append(" " * 14 + " ".join(f"{'平均 (最小-最大)':>15}" for _ in COLUMNS))
    for tag in ["natural", "fake", "hand", "neutral"]:
        rs = [r for r in records if r["tag"] == tag]
        if not rs:
            continue
        cells = []
        for c in COLUMNS:
            v = np.array([r[c] for r in rs], dtype=float)
            v = v[~np.isnan(v)]
            cells.append(f"{v.mean():.2f} ({v.min():.2f}-{v.max():.2f})" if len(v) else "-")
        out.append(f"{tag:8} {len(rs):>4} " + " ".join(f"{c:>17}" for c in cells))
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--fer-model", default=None, help="表情認識モデル（既定: models/fer_mobilefacenet.onnx）")
    args = ap.parse_args()

    cfg = load_config(args.config)
    base = Path(cfg["paths"]["model"]).parent
    fer_path = args.fer_model or str(base / "fer_mobilefacenet.onnx")
    d = cfg["detect"]

    cam = Camera(cfg["camera"]["device"], cfg["camera"]["width"], cfg["camera"]["height"],
                 cfg["camera"]["fps"]).start()
    analyzer = FaceAnalyzer(cfg["paths"]["model"], d["max_faces"])
    fer_model = ExpressionClassifier(fer_path)
    size = (d["analysis_width"], d["analysis_height"])

    data_dir = Path(cfg["paths"]["data_dir"])
    data_dir.mkdir(parents=True, exist_ok=True)
    csv_path = data_dir / f"compare_{datetime.now():%Y%m%d_%H%M%S}.csv"
    records: list[dict] = []
    counts = {"natural": 0, "fake": 0, "hand": 0, "neutral": 0}
    tag = None
    last_seq = -1
    t_last, n = time.time(), 0
    fps = 0.0

    print(__doc__)
    try:
        while True:
            frame, _, seq = cam.latest()
            if frame is None or seq == last_seq:
                if cv2.waitKey(10) & 0xFF == ord("q"):
                    break
                continue
            last_seq = seq
            small = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
            faces = analyzer.analyze(small)
            h, w = frame.shape[:2]
            rows = {"m": [], "fer": []}
            for i, f in enumerate(faces):
                pts = f.five_points(w, h)
                fer = fer_model.predict(frame, pts) if pts is not None else None
                m = metrics(f, fer)
                rows["m"].append(m)
                rows["fer"].append(fer)
                if tag:
                    records.append({"time": time.time(), "tag": tag, "face": i, **m,
                                    "fer_top": max(fer, key=fer.get) if fer else ""})
                    counts[tag] += 1

            n += 1
            if time.time() - t_last >= 1:
                fps = n / (time.time() - t_last)
                t_last, n = time.time(), 0

            view = frame.copy()
            draw(view, faces, rows, tag, counts, fps)
            cv2.imshow("smile compare", view)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key in TAGS:
                tag = TAGS[key]
    finally:
        cam.stop()
        analyzer.close()
        cv2.destroyAllWindows()
        if records:
            with open(csv_path, "w", newline="") as f:
                wr = csv.DictWriter(f, fieldnames=list(records[0].keys()))
                wr.writeheader()
                wr.writerows(records)
            print()
            print(summarize(records))
            print(f"\n全データ: {csv_path}")
        else:
            print("タグ付きの記録はありませんでした")


if __name__ == "__main__":
    main()
