#!/usr/bin/env bash
# systemd に2つのサービスを登録して自動起動を有効にする
set -euo pipefail
DIR="$(cd "$(dirname "$0")/.." && pwd)"
USER_NAME="$(id -un)"

for svc in smile-detector smile-uploader; do
  sed -e "s#__DIR__#${DIR}#g" -e "s#__USER__#${USER_NAME}#g" \
    "${DIR}/systemd/${svc}.service" | sudo tee "/etc/systemd/system/${svc}.service" > /dev/null
done
sudo systemctl daemon-reload
sudo systemctl enable --now smile-detector smile-uploader
systemctl --no-pager status smile-detector smile-uploader | head -20
