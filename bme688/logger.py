#!/usr/bin/env python3
"""ESP32 のシリアル出力を表示しながら logs/ に CSV で保存する（標準ライブラリだけで動く）
使い方: python3 logger.py [--port /dev/cu.usbserial-110] [--label perfume_a]"""
import argparse, datetime, glob, os, termios, time

p = argparse.ArgumentParser()
p.add_argument("--port", default=(glob.glob("/dev/cu.usbserial-*") + glob.glob("/dev/cu.wchusbserial*") + [""])[0])
p.add_argument("--label", default="test")
a = p.parse_args()
if not a.port:
    raise SystemExit("ESP32 が見つかりません")

fd = os.open(a.port, os.O_RDONLY | os.O_NOCTTY)
attr = termios.tcgetattr(fd)
attr[0] = 0; attr[1] = 0; attr[3] = 0
attr[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
attr[4] = attr[5] = termios.B115200
termios.tcsetattr(fd, termios.TCSANOW, attr)

os.makedirs("logs", exist_ok=True)
path = f"logs/{datetime.datetime.now():%Y%m%d_%H%M%S}_{a.label}.csv"
print(f"保存先: {path}（Ctrl+C で終了）")
with open(path, "w") as out, os.fdopen(fd, "rb", buffering=0) as ser:
    out.write("time,label,ms,temp_c,humidity_pct,pressure_hpa,gas_kohm\n")
    buf = b""
    try:
        while True:
            buf += ser.read(256)
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                s = line.decode(errors="ignore").strip()
                parts = s.split(",")
                if len(parts) == 5 and parts[0].isdigit():
                    _, t, h, pr, g = parts
                    print(f"温度 {t}℃  湿度 {h}%  気圧 {pr}hPa  ガス抵抗 {g}kΩ")
                    out.write(f"{datetime.datetime.now():%H:%M:%S},{a.label},{s}\n")
                    out.flush()
                elif s.startswith("#"):
                    print(s)
    except KeyboardInterrupt:
        print(f"\n保存しました: {path}")
