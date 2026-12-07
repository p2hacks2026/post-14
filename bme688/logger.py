#!/usr/bin/env python3
"""ESP32 のシリアル出力を表示しながら logs/ に CSV で保存する（標準ライブラリだけで動く）
使い方: python3 logger.py [--port /dev/cu.usbserial-110] [--label perfume_a] [--temps 400,100,...]"""
import argparse, datetime, glob, os, termios

# スケッチ bme688_fingerprint の HEATER_TEMPS と同じ（--temps の既定）
HEATER_TEMPS = [100, 133, 166, 200, 233, 266, 300, 333, 366, 400]
COMMON = "time,label,ms,temp_c,humidity_pct,pressure_hpa"


def gas_columns(temps):
    """温度の並びからガス列の名前を作る。同じ温度の2回目以降は g100_2, g100_3 …"""
    seen = {}
    names = []
    for t in temps:
        seen[t] = seen.get(t, 0) + 1
        names.append(f"g{t}" if seen[t] == 1 else f"g{t}_{seen[t]}")
    return names


def make_headers(temps):
    return {
        "basic": COMMON + ",gas_kohm",
        "fingerprint": COMMON + "".join(f",{c}" for c in gas_columns(temps)),
    }


HEADERS = make_headers(HEATER_TEMPS)


def parse_line(s):
    """1行を ("note", 文字列) / ("basic"|"fingerprint", 列のリスト) / None に分ける"""
    s = s.strip()
    if s.startswith("#"):
        return ("note", s)
    parts = s.split(",")
    if len(parts) == 5:
        kind = "basic"
    elif len(parts) == 4 + len(HEATER_TEMPS):
        kind = "fingerprint"
    else:
        return None
    if not parts[0].isdigit():
        return None
    try:
        [float(x) for x in parts[1:]]
    except ValueError:
        return None
    return (kind, parts)


def describe(kind, parts, temps=HEATER_TEMPS):
    """画面に出す1行"""
    if kind == "basic":
        _, t, h, pr, g = parts
        return f"温度 {t}℃  湿度 {h}%  気圧 {pr}hPa  ガス抵抗 {g}kΩ"
    _, t, h, _ = parts[:4]
    gas = " ".join(f"{c}:{float(g):.0f}" for c, g in zip(gas_columns(temps), parts[4:]))
    return f"温度 {t}℃ 湿度 {h}% 抵抗kΩ {gas}"


def open_serial(port):
    fd = os.open(port, os.O_RDONLY | os.O_NOCTTY)
    attr = termios.tcgetattr(fd)
    attr[0] = 0; attr[1] = 0; attr[3] = 0
    attr[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
    attr[4] = attr[5] = termios.B115200
    attr[6][termios.VMIN] = 1
    attr[6][termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSANOW, attr)
    return os.fdopen(fd, "rb", buffering=0)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", default=(glob.glob("/dev/cu.usbserial-*") + glob.glob("/dev/cu.wchusbserial*") + glob.glob("/dev/cu.SLAB_USBtoUART*") + [""])[0])
    p.add_argument("--label", default="test")
    p.add_argument("--temps", default=",".join(map(str, HEATER_TEMPS)),
                   help="スケッチの HEATER_TEMPS と同じ並び（カンマ区切り、10個）")
    a = p.parse_args()
    if not a.port:
        raise SystemExit("ESP32 が見つかりません")
    temps = [int(t) for t in a.temps.split(",")]
    if len(temps) != len(HEATER_TEMPS):
        raise SystemExit(f"--temps は {len(HEATER_TEMPS)} 個にしてください")
    headers = make_headers(temps)

    os.makedirs("logs", exist_ok=True)
    path = f"logs/{datetime.datetime.now():%Y%m%d_%H%M%S}_{a.label}.csv"
    print(f"保存先: {path}（Ctrl+C で終了）")
    # ESP32 が再起動せずヘッダ行が来ないことがあるので、CSV の形式は最初のデータ行で決める
    file_kind = None
    with open(path, "w") as out, open_serial(a.port) as ser:
        buf = b""
        # 最初の1行は行の途中から読み始めた切れ端のことがあるので捨てる
        skip_first = True
        try:
            while True:
                buf += ser.read(256)
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if skip_first:
                        skip_first = False
                        continue
                    r = parse_line(line.decode(errors="ignore"))
                    if r is None:
                        continue
                    kind, val = r
                    if kind == "note":
                        print(val)
                        continue
                    if file_kind is None:
                        file_kind = kind
                        out.write(headers[kind] + "\n")
                    print(describe(kind, val, temps))
                    if kind != file_kind:
                        print("# 列の形式が途中で変わったため、この行は保存しません")
                        continue
                    out.write(f"{datetime.datetime.now():%H:%M:%S},{a.label},{','.join(val)}\n")
                    out.flush()
        except KeyboardInterrupt:
            print(f"\n保存しました: {path}")


if __name__ == "__main__":
    main()
