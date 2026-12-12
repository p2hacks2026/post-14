// BME688 動作テスト（Freenove ESP32 WROOM）
// 配線: SDA=GPIO21, SCL=GPIO22, 3.3V, GND（SDA・SCL は 10kΩ で 3.3V へプルアップ）
// 出力: 115200bps、2秒ごとに CSV（ms,温度,湿度,気圧,ガス抵抗）。'#' で始まる行はお知らせ
#include <Wire.h>
#include <Adafruit_BME680.h>

Adafruit_BME680 bme(&Wire);

bool tryStart(int sda, int scl) {
  Wire.end();
  Wire.begin(sda, scl);
  Wire.setClock(100000);
  return bme.begin(0x77) || bme.begin(0x76);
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
  bme.setTemperatureOversampling(BME680_OS_8X);
  bme.setHumidityOversampling(BME680_OS_2X);
  bme.setPressureOversampling(BME680_OS_4X);
  bme.setIIRFilterSize(BME680_FILTER_SIZE_3);
  bme.setGasHeater(320, 150);
  Serial.println("ms,temp_c,humidity_pct,pressure_hpa,gas_kohm");
}

void loop() {
  if (bme.performReading()) {
    Serial.printf("%lu,%.2f,%.2f,%.2f,%.2f\n", millis(), bme.temperature, bme.humidity,
                  bme.pressure / 100.0, bme.gas_resistance / 1000.0);
  } else {
    Serial.println("# 読み取り失敗");
  }
  delay(2000);
}
