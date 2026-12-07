import unittest

from logger import HEADERS, HEATER_TEMPS, describe, parse_line

BASIC = "12345,24.50,40.10,1013.20,85.30"
FP = "23456,24.60,40.00,1013.10," + ",".join(f"{v:.2f}" for v in range(10, 110, 10))


class ParseLineTest(unittest.TestCase):
    def test_basic(self):
        kind, parts = parse_line(BASIC + "\r")
        self.assertEqual(kind, "basic")
        self.assertEqual(parts, BASIC.split(","))
        self.assertEqual(describe(kind, parts), "温度 24.50℃  湿度 40.10%  気圧 1013.20hPa  ガス抵抗 85.30kΩ")

    def test_fingerprint(self):
        kind, parts = parse_line(FP)
        self.assertEqual(kind, "fingerprint")
        self.assertEqual(len(parts), 14)
        text = describe(kind, parts)
        self.assertTrue(text.startswith("温度 24.60℃ 湿度 40.00%"))
        self.assertIn("100:10", text)
        self.assertIn("400:100", text)

    def test_headers_match_columns(self):
        self.assertEqual(len(HEADERS["basic"].split(",")), 2 + 5)
        self.assertEqual(len(HEADERS["fingerprint"].split(",")), 2 + 4 + len(HEATER_TEMPS))
        self.assertTrue(HEADERS["fingerprint"].endswith(",g366,g400"))

    def test_note(self):
        self.assertEqual(parse_line("# 一部の段階が無効\r\n"), ("note", "# 一部の段階が無効"))

    def test_broken(self):
        for s in [
            "",
            "12345,24.50,40.10",  # 途中で切れた行
            "12345,24.50,40.10,1013.20,abc",  # 数値でない
            "ms,temp_c,humidity_pct,pressure_hpa,gas_kohm",  # ヘッダ行
            "ms,temp_c,humidity_pct,pressure_hpa," + ",".join(f"g{t}" for t in HEATER_TEMPS),
            FP + ",1.00",  # 列が多い
        ]:
            self.assertIsNone(parse_line(s), s)


if __name__ == "__main__":
    unittest.main()
