#!/usr/bin/env bash
# Mac から実行：Cloudflare にログインして、R2 バケットを用意し、アルバムをデプロイする
set -euo pipefail
cd "$(dirname "$0")/.."

npm install --silent
if ! npx wrangler whoami 2>/dev/null | grep -q "You are logged in"; then
  echo "==> Cloudflare にログインします（ブラウザが開くので許可してください）"
  npx wrangler login
fi

echo "==> R2 バケット smile-album を用意します"
if npx wrangler r2 bucket list 2>/dev/null | grep -q "smile-album"; then
  echo "すでにあります"
else
  npx wrangler r2 bucket create smile-album
fi

if grep -q '"ADMIN_EMAILS": ""' wrangler.jsonc; then
  read -r -p "管理画面を使う人のメールアドレス（Cloudflare Access でログインするもの）: " EMAIL
  sed -i '' "s/\"ADMIN_EMAILS\": \"\"/\"ADMIN_EMAILS\": \"${EMAIL}\"/" wrangler.jsonc
fi

echo "==> デプロイします"
npx wrangler deploy
echo
echo "完了: https://album.osakana-biyori.online  （管理画面は /admin/）"
