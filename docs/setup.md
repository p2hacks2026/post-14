# 導入手順

!frame を一から動かすまでの手順です。Raspberry Pi 側の細かい使い方は [device/README.md](../device/README.md)、Web アルバム側は [web/README.md](../web/README.md) にあります。

用意するものは、Raspberry Pi 5（Raspberry Pi OS）、USB Webカメラ（eMeet C960 で確認）、Mac などの手元の PC、Cloudflare のアカウント、Cloudflare で管理しているドメインです。

## 1. R2 のバケットとトークンを作る

Cloudflare のダッシュボードで作業します。

1. R2 でバケット `smile-album` を作ります。公開アクセスは付けません。
2. R2 の「API トークンを管理」からトークンを作ります。権限は「オブジェクトの読み取りと書き込み」、対象はバケット `smile-album` だけにします。
3. 表示されるアカウントID、Access Key ID、Secret Access Key を控えます。Secret は一度しか表示されません。

## 2. アルバムの入口に鍵を掛ける

写真が見えるようになる前に、Cloudflare Zero Trust で Access を設定しておきます。

1. Access のアプリケーションをセルフホストで追加し、ドメインを `album.osakana-biyori.online` にします。
2. ポリシーで、見てよい人のメールアドレスや大学のメールのドメインを許可します。ログイン方法はワンタイム PIN で十分です。
3. 管理画面用にもう1つ追加します。ドメインは同じで、パスは `admin` と `api/admin` の2つ、許可するのは管理者のメールアドレスだけにします。

## 3. Raspberry Pi を用意する

Pi に Raspberry Pi OS を入れ、ホスト名を `smilecam`、ユーザーを `dlite3` にして、SSH を有効にしておきます（違う名前にした場合は、以下のコマンドの `dlite3@smilecam.local` を読み替えてください）。カメラを USB でつなぎます。

手元の PC でリポジトリのルートに移動し、次を実行します。コードを Pi の `~/smile_cam` に送り、ライブラリとモデルの準備、テスト、速度計測、自動起動の登録までを行います。

```bash
bash device/scripts/deploy.sh
```

続けて Pi に入り、R2 への接続を設定します。1で控えた3つの値を聞かれるので貼り付けます。

```bash
ssh dlite3@smilecam.local
cd ~/smile_cam
bash scripts/setup-r2.sh
```

置き場所の Wi-Fi を使うときは、Pi で次を実行します。保存済みの他の Wi-Fi より優先してつなぎ、切れたときも自動でつなぎ直します。

```bash
bash scripts/setup-wifi.sh <Wi-Fiの名前> <パスワード>
```

これで Pi は電源を挿すだけで撮影とアップロードを始めます。

## 4. Web アルバムをデプロイする

ドメインのネームサーバーが Cloudflare になっている必要があります。手元の PC で次を実行すると、Cloudflare へのログイン、R2 バケットの確認、デプロイまでを行います。初回は管理者のメールアドレスを聞かれるので、2の管理画面で許可したものを入れます。

```bash
bash web/scripts/deploy.sh
```

`https://album.osakana-biyori.online` を開いて、Access のログイン画面のあとにアルバムが出れば完成です。管理画面は `/admin/` です。

## 5. 置き場所に合わせて調整する

カメラを置く場所が決まったら、Pi で判定の様子を見ながら `config.toml` を調整します。サービスが動いているとカメラを開けないので、先に止めます。

```bash
sudo systemctl stop smile-detector
cd ~/smile_cam && source .venv/bin/activate
python -m smile_album.detector --debug
```

1秒ごとに状態と点数が出ます。真顔と笑顔のときの `smile` の値と、遠くの人の顔の大きさ `h` を見て、`smile_threshold` と `min_face_ratio` を決めます。終わったら `sudo systemctl start smile-detector` で戻します。

## 困ったとき

`カメラを開けませんでした` が続くときは、`v4l2-ctl --list-devices` でカメラが見えているかを確かめ、`config.toml` の `device` に `/dev/v4l/by-id/...-video-index0` を直接書きます。

アップロードが失敗するときは、Pi で `rclone ls r2:smile-album` を実行してエラーを見ます。ネットワークが戻れば、たまっていた写真は自動で送り直されます。

写真をアルバムから外したいときは、管理画面でその写真をクリックすると非表示になります。もう一度クリックすると戻ります。
