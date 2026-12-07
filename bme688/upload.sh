#!/bin/bash
# コンパイルして ESP32 に書き込む。ポートは自動で探す（引数で指定も可）
set -euo pipefail
cd "$(dirname "$0")"
PORT="${1:-$(ls /dev/cu.usbserial-* /dev/cu.wchusbserial* /dev/cu.SLAB_USBtoUART* 2>/dev/null | head -1 || true)}"
[ -z "$PORT" ] && { echo "ESP32 が見つかりません。USB ケーブルを確認してください"; exit 1; }
echo "ポート: $PORT"
arduino-cli compile --fqbn esp32:esp32:esp32 bme688_test
arduino-cli upload --fqbn esp32:esp32:esp32:UploadSpeed=115200 -p "$PORT" bme688_test
