# 笑顔アルバム

研究室に置いた Raspberry Pi 5 と USB Webカメラ（eMeet C960）が笑顔を見つけて撮影し、10分ごとに一番いい1枚だけを Cloudflare R2 に上げる。メンバーは Cloudflare Access でログインして `album.osakana-biyori.online` で見る。

```
smile-album/
  pi/       … Raspberry Pi に置くもの（~/smile_cam にコピーする）
    smile_album/   判定プロセスとアップロードプロセス
    config.example.toml
    scripts/       セットアップとサービス登録
    systemd/       サービス定義
    tests/         カメラ無しで動くテスト
  worker/   … Cloudflare Worker とアルバムのページ（手元のPCからデプロイする）
```

## 構成

Pi では2つのプロセスが別々の systemd サービスとして動く。

`smile-detector` はカメラの最新フレームを受け取り、動き検知 → MediaPipe Face Landmarker で顔と表情 → ブレ・見切れの判定、の順にふるいにかけて点数を付ける。人がいない間は IDLE（動き検知だけ、2fps）、動きがあれば DETECT、顔があれば TRACK（10fps）と処理の重さを切り替える。最初の笑顔が出た時点から10分の枠を始め、その間の最高点の1枚を `data/candidate/` に持ち続け、枠が終わったら `data/pending/` に写真・サムネイル・メタデータを置く。笑顔かどうかは口角（mouthSmile）で決め、点数は「笑顔の人数 × 3 + 笑顔の質」から目つぶり・ブレ・見切れを引いたもの。笑顔の質は、目を細める値（eyeSquint）＋表情認識モデル（OpenCV Zoo の MobileFaceNet）の happy の確率＋口の開き（上限付き）で、口角の値そのものは入れない。

`smile-uploader` は `data/pending/` を見て、rclone で R2 の `photos/` と `thumbs/` に上げ、`data/index.json` に追記してそれも上げ、終わったら `data/uploaded/` に移す。失敗したら pending に残り、次の周期でやり直す。

Worker は `/api/photos` でアルバムに載せる写真の一覧（管理画面で隠した写真を除いたもの）を返し、`/img/photos/...` と `/img/thumbs/...` で画像を返し、それ以外は `public/` のページを返す。アルバムは見開きのページで、表紙のあとは `public/layouts.js` の9種類のレイアウトを順に使い、撮られた順に写真の枠を埋めていく。まだ写真が入っていない枠はグレーで表示する。

管理画面 `/admin/` では、写真ごとにアルバムに表示するか隠すかを切り替えられる。隠した写真の一覧は R2 の `album-state.json` に保存され、写真そのものは消えない。管理画面と `/api/admin/*` は、Worker の設定 `ADMIN_EMAILS` に書いたメールアドレスの人（Cloudflare Access でログインした人）しか使えない。手元の `wrangler dev` では `worker/.dev.vars` の `LOCAL_ADMIN=1` で使える（このファイルはデプロイされない）。

---

## 導入手順

### 1. Pi にファイルを置く

手元のPCで（zip を保存したフォルダで）:

```bash
scp smile-album.zip dlite3@smilecam.local:~
```

Pi で:

```bash
cd ~
unzip -o smile-album.zip
cp -r smile-album/pi/. ~/smile_cam/
cd ~/smile_cam
source .venv/bin/activate
```

### 2. OpenCV の重複を直してセットアップ

`opencv-python` と `opencv-contrib-python` が両方入っていると cv2 が壊れることがあるので、contrib だけにする。

```bash
pip uninstall -y opencv-python opencv-contrib-python
bash scripts/setup.sh
python -m pytest -q tests      # 7 passed なら OK（pytest が無ければ pip install pytest）
```

`setup.sh` はモデル（`models/face_landmarker.task`）のダウンロード、`config.toml` の作成、依存パッケージのインストールをする。

### 3. 判定を目で見て、しきい値を決める

```bash
python -m smile_album.detector --debug
```

1秒ごとに次のような行が出る。Ctrl+C で止まる。

```
[TRACK ] loop=10.0/s motion=0.031 faces=2 score=2.75 people=2 best=2.80 smile=0.80 blink=0.10 h=0.22 | smile=0.70 ...
```

カメラを設置する場所で、真顔と笑顔それぞれの `smile`、遠くの人の `h`（顔の高さの割合）を見て、`config.toml` の `smile_threshold` と `min_face_ratio` を調整する。`loop` が TRACK のとき 10/s を大きく下回るなら `analysis_width/height` を 320x180 に下げる。

枠を短くして、確定まで流れるか試す:

```bash
python -m smile_album.detector --debug --window 60
ls data/pending/      # 1分後に .jpg .thumb.jpg .json が出来ていれば OK
```

### 4. R2 バケットと API トークン（Cloudflare ダッシュボード）

1. R2 → バケットを作成 → 名前 `smile-album`（公開アクセスは付けない）
2. R2 → API トークンを管理 → 作成。権限は「オブジェクトの読み取りと書き込み」、対象は `smile-album` だけ
3. 表示される Access Key ID、Secret Access Key、アカウントID を控える（Secret は一度しか表示されない）

### 5. Pi に rclone を設定

```bash
sudo apt install -y rclone
rclone config create r2 s3 provider=Cloudflare \
  access_key_id=<Access Key ID> \
  secret_access_key=<Secret Access Key> \
  endpoint=https://<アカウントID>.r2.cloudflarestorage.com \
  acl=private no_check_bucket=true
rclone ls r2:smile-album        # エラーが出なければ接続OK（空なら何も出ない）
```

トークンをバケット1つに絞っているので、`no_check_bucket=true` を付けてバケットの作成確認をさせない。

手順3で作った pending を試しに上げる:

```bash
python -m smile_album.uploader --once
rclone ls r2:smile-album       # photos/ thumbs/ index.json が見えればOK
```

### 6. Access を先に設定する（Cloudflare Zero Trust）

本番の写真が見えるようになる前に、ページの入り口に鍵を掛けておく。

1. Zero Trust → Access → アプリケーション → 追加 → セルフホスト
2. ドメイン: `album.osakana-biyori.online`
3. ポリシー: アクション「許可」、条件に研究室メンバーのメールアドレス（または「末尾が @大学のドメイン のメール」）
4. ログイン方法はワンタイムPIN（メールでコードが届く）でよい
5. 管理画面用に、もう1つセルフホストのアプリケーションを追加する。ドメインは `album.osakana-biyori.online`、パスは `admin` と `api/admin` の2つ、ポリシーは自分のメールアドレスだけを許可

### 7. Worker をデプロイ（手元のPC）

`osakana-biyori.online` の DNS（ネームサーバー）が Cloudflare になっている必要がある。お名前.com のネームサーバーのままなら、先に Cloudflare にサイトを追加してネームサーバーを切り替える。

デプロイの前に、`worker/wrangler.jsonc` の `ADMIN_EMAILS` に管理者のメールアドレスを書く（手順6の5で許可したものと同じ）。

```bash
cd smile-album/worker
npm install
npx wrangler login
npx wrangler deploy
```

`https://album.osakana-biyori.online` を開いて、Access のログイン画面 → アルバムの順に出れば完成。管理画面は `https://album.osakana-biyori.online/admin/`。

ローカルで試すだけなら、`npm run seed` で `pi/data` の写真を仮の R2 に入れてから `npx wrangler dev` を起動し、http://localhost:8787 （管理画面は http://localhost:8787/admin/ ）を開く。

### 8. Pi で常駐させる

デバッグ実行を止めてから（カメラは同時に1つのプロセスしか開けない）:

```bash
bash scripts/install-services.sh
```

これで再起動しても自動で立ち上がる。ログの見方:

```bash
journalctl -u smile-detector -f
journalctl -u smile-uploader -f
sudo systemctl restart smile-detector     # config.toml を変えたとき
```

---

## データの置き場所

```
~/smile_cam/data/
  candidate/   暫定ベスト（枠の途中。再起動しても引き継ぐ）
  pending/     確定済み・未アップロード
  uploaded/    アップロード済み（keep_uploaded_days 日で消える）
  broken/      写真本体が無かったメタデータ
  index.json   アルバム一覧の正本（R2 の index.json はこのコピー）
```

採用されなかったフレームはメモリ上で捨てるだけでディスクには書かない。

## R2 上のキー

```
photos/2026/12/12/20261212_134012_p2_s287.jpg   p=笑顔の人数, s=点数×100
thumbs/2026/12/12/20261212_134012_p2_s287.jpg   長辺400px
index.json                                       新しい順の一覧
```

## 困ったとき

- `カメラを開けませんでした` が続く: `v4l2-ctl --list-devices` で認識を確認。`config.toml` の `device` に `/dev/v4l/by-id/...-video-index0` を直接書く
- `rclone 失敗`: `rclone ls r2:smile-album` を手で打ってエラー内容を見る。ネットワークが戻れば自動で再送される
- 写真をアルバムから外したい: 管理画面 `/admin/` でその写真をクリックして非表示にする（もう一度クリックで戻る）
- 写真を完全に消したい: R2 から `photos/` と `thumbs/` の該当キーを消し、Pi の `data/index.json` から該当行を消して `rclone copyto data/index.json r2:smile-album/index.json`
