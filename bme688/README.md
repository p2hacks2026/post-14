# BME688 におい計測（Freenove ESP32 WROOM）

BME688 のガス抵抗を ESP32 で読み、Mac に CSV で記録する。

## 配線

| BME688 | ESP32 |
|---|---|
| VCC | 3.3V |
| GND | GND |
| SDA | GPIO21 |
| SCL | GPIO22 |

- SDA・SCL はそれぞれ 10kΩ で 3.3V へプルアップする。
- I2C アドレスは 0x77 か 0x76（スケッチが両方試す）。SDA と SCL を逆に挿しても動くが、起動時に `#` のお知らせが出る。

## 2つのスケッチ

| スケッチ | ライブラリ | ヒーター | 出力（約） |
|---|---|---|---|
| `bme688_test` | Adafruit BME680 | 320℃ 1段だけ | 2秒ごとに1行、5列 |
| `bme688_fingerprint` | Bosch BME68x Sensor library | 100〜400℃ の10段（各150ms、sequential mode） | 4.5秒ごとに1行、14列 |

- `bme688_test` は配線とセンサーの動作確認用。
- `bme688_fingerprint` は温度ごとの抵抗の並びを「指紋」としてとる。10段すべてが有効（ガス測定が有効かつヒーター安定）な周だけ出し、無効が混じった周は `# 一部の段階が無効` を出して捨てる。
- ヒーター温度の並びはスケッチの `HEATER_TEMPS` と `logger.py` の `HEATER_TEMPS` の2か所にある。変えるときは両方そろえる。

## 使い方

### VS Code のタスク（コマンドパレット → Tasks: Run Task）

| タスク | すること |
|---|---|
| ESP32: コンパイル | `bme688_test` をコンパイル |
| ESP32: 書き込み | logger.py を止めてから `bme688_test` を書き込み |
| ESP32: 指紋のコンパイル | `bme688_fingerprint` をコンパイル |
| ESP32: 指紋の書き込み | logger.py を止めてから `bme688_fingerprint` を書き込み |
| ログ記録 | ラベルを聞いてから logger.py で記録を始める |

### 手で動かす（`bme688/` で）

```sh
./upload.sh                        # bme688_test を書き込み（ポートは自動で探す）
./upload.sh bme688_fingerprint     # 指紋のスケッチを書き込み
./upload.sh bme688_fingerprint /dev/cu.usbserial-110   # ポートを指定
python3 -u logger.py --label perfume_a   # 記録。Ctrl+C で終了
python3 -m unittest                # logger.py のテスト
```

- ラベルに `,` と `/` は使わない（CSV の列とファイル名が壊れる）。
- 書き込みの前に logger.py を止める（ポートを使ったままだと書き込めない）。
- logger.py は標準ライブラリだけで動く（pyserial は不要）。

## CSV の列

保存先は `logs/日時_ラベル.csv`。形式は最初のデータ行の列数で決まる（ESP32 が再起動せずヘッダ行が来ないことがあるため）。途中で形式が変わった行は画面に出すだけで保存しない。

| 列 | 内容 |
|---|---|
| time | Mac で受け取った時刻 |
| label | `--label` の値 |
| ms | ESP32 の起動からのミリ秒 |
| temp_c | 温度（℃） |
| humidity_pct | 湿度（%） |
| pressure_hpa | 気圧（hPa） |
| gas_kohm | ガス抵抗（kΩ）。`bme688_test` のとき |
| g100〜g400 | ヒーター 100,133,166,200,233,266,300,333,366,400℃ でのガス抵抗（kΩ）。`bme688_fingerprint` のとき |

`bme688_test` の CSV で gas_kohm が 0.00 の行は、ガスの測定が無効だった印。

指紋の行の温度・湿度・気圧は、10段のうち最後の段（400℃）を測ったときの値。

## logs/ は git に上げない

計測データは各自の手元に置く。`logs` はリポジトリの `.gitignore` で除外済み。
