#!/bin/bash
# コンパイルして ESP32 に書き込む。使い方: ./upload.sh [スケッチ名(既定 bme688_test)] [ポート]
set -euo pipefail
cd "$(dirname "$0")"
SKETCH="${1:-bme688_test}"
PORT="${2:-$(ls /dev/cu.usbserial-* /dev/cu.wchusbserial* /dev/cu.SLAB_USBtoUART* 2>/dev/null | head -1 || true)}"
[ -z "$PORT" ] && { echo "ESP32 が見つかりません。USB ケーブルを確認してください"; exit 1; }
echo "スケッチ: $SKETCH  ポート: $PORT"
arduino-cli compile --fqbn esp32:esp32:esp32 "$SKETCH"
arduino-cli upload --fqbn esp32:esp32:esp32:UploadSpeed=115200 -p "$PORT" "$SKETCH"
