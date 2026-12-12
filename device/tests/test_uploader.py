"""R2 へのアップロードと、失敗したときのやり直しのテスト。"""
import json
import stat

from helpers import SCORE, Clock, face, textured
from smile_album.selection.scoring import score_frame
from smile_album.selection.selector import BestShotSelector
from smile_album.uploader import Uploader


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
