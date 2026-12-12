#!/usr/bin/env bash
# Pi で実行：rclone に Cloudflare R2 の接続設定を作り、つながるか確認する
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v rclone > /dev/null; then
  echo "rclone をインストールします"
  sudo apt-get update -qq && sudo apt-get install -y -qq rclone
fi

echo "Cloudflare の R2 API トークンの画面に出ている値を入力してください"
read -r -p "アカウントID: " ACCOUNT_ID
read -r -p "アクセスキーID: " ACCESS_KEY
read -r -s -p "シークレットアクセスキー（入力しても表示されません）: " SECRET_KEY; echo

rclone config create r2 s3 provider=Cloudflare \
  access_key_id="$ACCESS_KEY" secret_access_key="$SECRET_KEY" \
  endpoint="https://${ACCOUNT_ID}.r2.cloudflarestorage.com" \
  acl=private no_check_bucket=true > /dev/null

echo "接続を確認します"
echo "connection test $(date)" > /tmp/r2-test.txt
if rclone copyto /tmp/r2-test.txt r2:smile-album/_test/connection.txt && rclone deletefile r2:smile-album/_test/connection.txt; then
  echo "OK: R2 に書き込めました"
  sudo systemctl restart smile-uploader 2>/dev/null || true
  echo "アップロードのサービスを再起動しました。journalctl -u smile-uploader -f で様子を見られます"
else
  echo "NG: 書き込めませんでした。アカウントID・キー・トークンの権限（smile-album の読み書き）を確認してください"
  exit 1
fi
