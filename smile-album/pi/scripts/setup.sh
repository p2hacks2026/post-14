#!/usr/bin/env bash
# 初回セットアップ：モデルのダウンロードと設定ファイルの用意
set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p models data
if [ ! -s models/face_landmarker.task ]; then
  echo "Face Landmarker のモデルをダウンロードします"
  curl -fL --progress-bar -o models/face_landmarker.task \
    https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
fi

if [ ! -s models/fer_mobilefacenet.onnx ]; then
  echo "表情認識モデル（比較用）をダウンロードします"
  curl -fL --progress-bar -o models/fer_mobilefacenet.onnx \
    https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/facial_expression_recognition/facial_expression_recognition_mobilefacenet_2022july.onnx
fi

if [ ! -f config.toml ]; then
  cp config.example.toml config.toml
  echo "config.toml を作りました"
fi

if [ -d .venv ]; then
  # opencv-python と opencv-contrib-python が両方あると cv2 が壊れるので contrib だけにする
  if ./.venv/bin/pip show opencv-python > /dev/null 2>&1; then
    ./.venv/bin/pip uninstall -y opencv-python opencv-contrib-python
  fi
  ./.venv/bin/pip install -q -r requirements.txt
else
  echo ".venv が見つかりません。python3 -m venv .venv を作ってから再実行してください"
  exit 1
fi
echo "セットアップ完了"
