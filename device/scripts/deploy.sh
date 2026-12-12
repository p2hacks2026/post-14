#!/usr/bin/env bash
# Mac から実行：Pi にコードを送り、セットアップ・テスト・速度計測・サービス登録までまとめて行う
#   bash device/scripts/deploy.sh                       （既定: dlite3@smilecam.local）
#   bash device/scripts/deploy.sh dlite3@172.20.10.2    （名前でつながらないとき）
set -euo pipefail
PI="${1:-dlite3@smilecam.local}"
DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "==> 1/3 Pi ($PI) にコードを送ります（パスワードを聞かれたら Pi のパスワード）"
# --delete で、リポジトリから消したファイルは Pi からも消す（写真・モデル・設定は除外しているので残る）
rsync -av --delete --exclude .venv --exclude data --exclude models --exclude config.toml \
  --exclude __pycache__ --exclude .pytest_cache "$DIR/" "$PI:~/smile_cam/"

echo "==> 2/3 Pi でセットアップ、テスト、速度計測（カメラの前に座って、ときどき笑ってください）"
ssh -t "$PI" 'set -e
cd ~/smile_cam
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -q pytest
bash scripts/setup.sh
python -m pytest -q tests
sudo systemctl stop smile-detector 2>/dev/null || true
python -m smile_album.tools.bench --sec 20'

echo "==> 3/3 自動起動のサービスを登録します（sudo のパスワードを聞かれることがあります）"
ssh -t "$PI" 'cd ~/smile_cam && bash scripts/install-services.sh'

echo
echo "完了。Pi は再起動しても自動で撮影とアップロードを始めます。"
echo "R2 の接続がまだなら、Pi で  cd ~/smile_cam && bash scripts/setup-r2.sh  を実行してください。"
