# device（Raspberry Pi 側）

研究室に置く Raspberry Pi 5 で動くプログラムです。USB Webカメラの映像から笑顔を見つけて、3分ごとに一番いい1枚を Cloudflare R2 に上げます。Pi では `~/smile_cam` にこのフォルダの中身を置いて動かします。

```text
device/
├── smile_album/            Python のパッケージ
│   ├── detector.py         常駐プロセス1：笑顔の判定と撮影
│   ├── uploader.py         常駐プロセス2：R2 へのアップロード
│   ├── config.py           設定の読み込み（既定値もここ）
│   ├── state.py            処理の重さの切り替え（IDLE / DETECT / TRACK）
│   ├── fsutil.py           途中で電源が落ちても壊れないファイル書き込み
│   ├── vision/             カメラ映像から値を取り出す
│   │   ├── camera.py       カメラから最新のフレームを受け取る（抜けたらつなぎ直す）
│   │   ├── motion.py       動き検知
│   │   ├── face.py         MediaPipe Face Landmarker で顔と表情の値を出す
│   │   └── expression.py   OpenCV Zoo の表情認識モデルで喜びの確率を出す
│   ├── selection/          点数を付けて1枚を選ぶ
│   │   ├── scoring.py      1フレームの点数
│   │   └── selector.py     3分ごとにベストの1枚を確定する
│   └── tools/              開発用（常駐プロセスからは使わない）
│       ├── compare.py      表情ごとの値を記録する比較ツール
│       └── bench.py        処理速度の計測
├── tests/                  カメラやモデルがなくても動くテスト
├── scripts/                セットアップと配置のスクリプト
├── systemd/                常駐サービスの定義
├── config.example.toml     設定の見本（コピーして config.toml を作る）
├── requirements.txt
└── pyproject.toml          pytest の設定
```

## 2つのプロセス

`smile-detector`（`python -m smile_album.detector`）がカメラの映像を見て、動き検知、顔と表情の値、ブレや見切れの順にふるいにかけて点数を付けます。人がいない間は動き検知だけを2回/秒、顔が写っている間は10回/秒判定します。最初の笑顔が出たときから3分の枠を始め、その間で一番点数の高い1枚を `data/candidate/` に持ち続けます。枠が終わったら写真とサムネイルとメタデータを `data/pending/` に置きます。

`smile-uploader`（`python -m smile_album.uploader`）は `data/pending/` を見て、rclone で R2 の `photos/` と `thumbs/` に上げ、`data/index.json` を更新してそれも上げます。終わったものは `data/uploaded/` に移します。失敗したら pending に残して、次の周期で送り直します。

2つは別々の systemd サービスなので、ネットワークが切れても撮影は止まりません。

## よく使うコマンド

Mac からまとめて配置するときは、リポジトリのルートで次を実行します。コードの送信、ライブラリとモデルの準備、テスト、速度計測、自動起動の登録までを行います。

```bash
bash device/scripts/deploy.sh                    # 既定は dlite3@smilecam.local
bash device/scripts/deploy.sh dlite3@172.20.10.2 # 名前でつながらないとき
```

Pi の上では `~/smile_cam` で次のように使います。

```bash
source .venv/bin/activate
python -m smile_album.detector --debug            # 1秒ごとに状態と点数を表示する
python -m smile_album.detector --debug --window 60 # 枠を60秒にして確定まで試す
python -m smile_album.uploader --once             # pending を1回だけ上げる
python -m smile_album.tools.bench --sec 20        # 処理速度を測る
python -m smile_album.tools.compare               # 表情ごとの値を記録する（画面のある Mac で使う）
python -m pytest -q                               # テスト
```

同じコードは Mac でも動くので、判定の調整は手元のカメラで先に済ませられます。

## 設定

`config.toml` は `config.example.toml` をコピーして作ります（`scripts/setup.sh` が自動で作ります）。書かなかった項目は `smile_album/config.py` の既定値が使われます。変えたら `sudo systemctl restart smile-detector` で反映します。

## データの置き場所

```text
~/smile_cam/data/
├── candidate/   選んでいる途中の1枚（再起動しても引き継ぐ）
├── pending/     確定したがまだ上げていない写真
├── uploaded/    上げ終わった写真（keep_uploaded_days 日で消える）
├── broken/      写真本体がなかったメタデータ
└── index.json   アルバムの写真一覧の正本（R2 の index.json はこのコピー）
```

採用しなかったフレームはメモリの上で捨てるだけで、ディスクには書きません。

## スクリプト

| ファイル | どこで実行するか | すること |
| --- | --- | --- |
| `scripts/deploy.sh` | Mac | Pi へのコード送信からサービス登録まで |
| `scripts/setup.sh` | Pi | ライブラリとモデルの準備、config.toml の作成 |
| `scripts/install-services.sh` | Pi | 2つのサービスを登録して自動起動にする |
| `scripts/setup-r2.sh` | Pi | rclone に R2 の接続を設定して書き込みを試す |
| `scripts/setup-wifi.sh` | Pi | Wi-Fi を追加し、切れたら自動でつなぎ直す |

## ログ

```bash
journalctl -u smile-detector -f
journalctl -u smile-uploader -f
```
