// BME688 熱した直後の測り方（Freenove ESP32 WROOM）
// 400℃で熱した直後に 100℃・200℃で続けて測り、膜が戻っていく途中のガス抵抗を1行にして出す
// 出力: 115200bps。'#' で始まる行はお知らせ
#include <Wire.h>
#include "bme68xLibrary.h"

const uint8_t STEPS = 10;
// logger.py の --temps と同じ並びにすること
uint16_t HEATER_TEMPS[STEPS] = {400, 100, 100, 100, 100, 400, 200, 200, 200, 200};
uint16_t HEATER_MS[STEPS] = {500, 100, 100, 300, 1000, 500, 100, 100, 300, 1000};
const uint8_t VALID = BME68X_GASM_VALID_MSK | BME68X_HEAT_STAB_MSK;

Bme68x bme;
float gasKohm[STEPS];
bool gasValid[STEPS];

bool tryStart(int sda, int scl) {
  Wire.end();
  Wire.begin(sda, scl);
  Wire.setClock(100000);
  const uint8_t addrs[2] = {0x77, 0x76};
  for (uint8_t addr : addrs) {
    bme.begin(addr, Wire);
    if (bme.checkStatus() != BME68X_ERROR) return true;
  }
  return false;
}

void setup() {
  Serial.begin(115200);
  delay(500);
  if (tryStart(21, 22)) {
    Serial.println("# BME688 OK (SDA=21, SCL=22)");
  } else if (tryStart(22, 21)) {
    Serial.println("# BME688 OK ただし SDA と SCL が逆に挿さっています (SDA=22, SCL=21)");
  } else {
    Serial.println("# BME688 が見つかりません。3.3V・GND・SDA・SCL の配線を確認してください");
    while (true) delay(1000);
  }
  bme.setTPH();
  // 熱した直後をとるため段の間に休みを入れない
  bme.setSeqSleep(BME68X_ODR_NONE);
  bme.setHeaterProf(HEATER_TEMPS, HEATER_MS, STEPS);
  bme.setOpMode(BME68X_SEQUENTIAL_MODE);
  Serial.println("# 熱した直後の測り方: 10段階 (400→100℃, 400→200℃)、約4.4秒ごとに1行");
  Serial.print("ms,temp_c,humidity_pct,pressure_hpa");
  for (uint8_t i = 0; i < STEPS; i++) Serial.printf(",g%u", HEATER_TEMPS[i]);
  Serial.println();
}

void loop() {
  // 一番短い段 (100ms) より短い間隔で取り出す
  delay(50);
  if (!bme.fetchData()) return;
  bme68xData data;
  uint8_t left;
  do {
    left = bme.getData(data);
    if (data.gas_index >= STEPS) continue;
    gasValid[data.gas_index] = (data.status & VALID) == VALID;
    gasKohm[data.gas_index] = data.gas_resistance / 1000.0;
    if (data.gas_index != STEPS - 1) continue;

    bool allValid = true;
    for (uint8_t i = 0; i < STEPS; i++) allValid &= gasValid[i];
    if (!allValid) {
      Serial.println("# 一部の段階が無効");
    } else {
      Serial.printf("%lu,%.2f,%.2f,%.2f", millis(), data.temperature, data.humidity,
                    data.pressure / 100.0);
      for (uint8_t i = 0; i < STEPS; i++) Serial.printf(",%.2f", gasKohm[i]);
      Serial.println();
    }
    for (uint8_t i = 0; i < STEPS; i++) gasValid[i] = false;
  } while (left);
}
