"""アップロードプロセス。

pending/ にある確定済みの写真（.json があるもの）を rclone で R2 に上げ、
index.json に追記してそれも上げ、最後に uploaded/ へ移す。
失敗したら pending/ に残るので、次の周期で自動的にやり直す。

  python -m smile_album.uploader          # 常駐
  python -m smile_album.uploader --once   # 1回だけ処理して終わる
"""
from __future__ import annotations

import argparse
import json
import logging
import shutil
import signal
import subprocess
import time
from pathlib import Path

from .config import load_config
from .fsutil import atomic_write_json

log = logging.getLogger("smile_album.uploader")


class Uploader:
    def __init__(self, data_dir: str | Path, remote: str, keep_uploaded_days: float = 7,
                 rclone: str = "rclone"):
        self.data_dir = Path(data_dir)
        self.pending = self.data_dir / "pending"
        self.uploaded = self.data_dir / "uploaded"
        self.index_path = self.data_dir / "index.json"
        self.remote = remote.rstrip("/")
        self.keep_days = keep_uploaded_days
        self.rclone = rclone
        self.pending.mkdir(parents=True, exist_ok=True)
        self.uploaded.mkdir(parents=True, exist_ok=True)

    def _copy(self, src: Path, dest: str, content_type: str) -> None:
        cmd = [self.rclone, "copyto", str(src), f"{self.remote}/{dest}",
               "--header-upload", f"Content-Type: {content_type}",
               "--retries", "3", "--low-level-retries", "5"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            raise RuntimeError(f"rclone 失敗 ({dest}): {r.stderr.strip()[-500:]}")

    def _load_index(self) -> list[dict]:
        if not self.index_path.exists():
            return []
        try:
            return json.loads(self.index_path.read_text())
        except Exception:
            log.exception("index.json が読めません。作り直します")
            return []

    def process_once(self) -> int:
        metas = sorted(self.pending.glob("*.json"))
        if not metas:
            return 0
        index = self._load_index()
        keys = {e["key"] for e in index}
        done = 0
        for meta_path in metas:
            name = meta_path.stem
            photo = self.pending / f"{name}.jpg"
            thumb = self.pending / f"{name}.thumb.jpg"
            try:
                meta = json.loads(meta_path.read_text())
                key = meta["key"]
                if not photo.exists():
                    log.warning("写真が無いので broken/ に移します: %s", name)
                    broken = self.data_dir / "broken"
                    broken.mkdir(exist_ok=True)
                    shutil.move(str(meta_path), broken / meta_path.name)
                    continue
                self._copy(photo, f"photos/{key}", "image/jpeg")
                if thumb.exists():
                    self._copy(thumb, f"thumbs/{key}", "image/jpeg")
                if key not in keys:
                    index.append(meta)
                    keys.add(key)
                index.sort(key=lambda e: e["takenAt"], reverse=True)
                atomic_write_json(self.index_path, index)
                self._copy(self.index_path, "index.json", "application/json")
            except Exception as e:
                log.error("アップロードに失敗しました（次回やり直します）: %s", e)
                break  # ネットワーク不調のことが多いので、残りは次の周期に回す

            dest_dir = self.uploaded / key.rsplit("/", 1)[0]
            dest_dir.mkdir(parents=True, exist_ok=True)
            for p in (photo, thumb, meta_path):
                if p.exists():
                    shutil.move(str(p), dest_dir / p.name)
            log.info("アップロードしました: %s", key)
            done += 1
        return done

    def cleanup(self) -> None:
        if not self.keep_days:
            return
        limit = time.time() - self.keep_days * 86400
        for p in self.uploaded.rglob("*"):
            if p.is_file() and p.stat().st_mtime < limit:
                p.unlink()
        for d in sorted((p for p in self.uploaded.rglob("*") if p.is_dir()), reverse=True):
            try:
                d.rmdir()
            except OSError:
                pass


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = load_config(args.config)
    u = cfg["upload"]
    up = Uploader(cfg["paths"]["data_dir"], u["remote"], u["keep_uploaded_days"])

    if args.once:
        n = up.process_once()
        up.cleanup()
        log.info("%d 件アップロードしました", n)
        return

    stop = {"flag": False}
    signal.signal(signal.SIGTERM, lambda *_: stop.update(flag=True))
    signal.signal(signal.SIGINT, lambda *_: stop.update(flag=True))
    log.info("開始しました（%s、%d 秒ごと）", u["remote"], u["interval_sec"])
    last_cleanup = 0.0
    while not stop["flag"]:
        up.process_once()
        if time.time() - last_cleanup > 3600:
            up.cleanup()
            last_cleanup = time.time()
        for _ in range(int(u["interval_sec"] * 10)):
            if stop["flag"]:
                break
            time.sleep(0.1)


if __name__ == "__main__":
    main()
