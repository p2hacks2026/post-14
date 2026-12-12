#!/usr/bin/env bash
# Pi で実行：Wi-Fi を追加して、切れても自動でつなぎ直すようにする
#   bash scripts/setup-wifi.sh <Wi-Fiの名前> <パスワード>
#   bash scripts/setup-wifi.sh <Wi-Fiの名前>          （パスワードなしの Wi-Fi）
# 追加した Wi-Fi は、保存済みの他の Wi-Fi（テザリングなど）より優先してつなぐ。
set -euo pipefail
SSID="${1:?Wi-Fi の名前を指定してください}"
PASS="${2:-}"
NAME="smilecam-${SSID}"

if nmcli -t -f NAME connection show | grep -qx "$NAME"; then
  sudo nmcli connection delete "$NAME" > /dev/null
fi
if [ -n "$PASS" ]; then
  sudo nmcli connection add type wifi con-name "$NAME" ifname wlan0 ssid "$SSID" \
    wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$PASS" > /dev/null
else
  sudo nmcli connection add type wifi con-name "$NAME" ifname wlan0 ssid "$SSID" > /dev/null
fi
# 優先度を高くして、何回失敗しても自動接続を諦めないようにする
sudo nmcli connection modify "$NAME" connection.autoconnect yes \
  connection.autoconnect-priority 20 connection.autoconnect-retries 0
echo "Wi-Fi「${SSID}」を追加しました（優先してつなぎます）"

# ---- 切れたら1分ごとにつなぎ直す仕組み ----
sudo tee /usr/local/bin/wifi-watchdog.sh > /dev/null <<'EOF'
#!/bin/bash
# wlan0 が切れていたら、保存済みの Wi-Fi のうち見つかったものに優先度の順でつなぎ直す
state=$(nmcli -t -f GENERAL.STATE device show wlan0 2>/dev/null | cut -d: -f2)
[[ "$state" == 100* ]] && exit 0
iw dev wlan0 set power_save off 2>/dev/null
nmcli device wifi rescan ifname wlan0 2>/dev/null
sleep 5
logger -t wifi-watchdog "切断を検知したので再接続します"
nmcli device connect wlan0 > /dev/null 2>&1 || logger -t wifi-watchdog "再接続に失敗しました（次の周期で再試行）"
EOF
sudo chmod +x /usr/local/bin/wifi-watchdog.sh

sudo tee /etc/systemd/system/wifi-watchdog.service > /dev/null <<'EOF'
[Unit]
Description=Reconnect Wi-Fi if disconnected
[Service]
Type=oneshot
ExecStart=/usr/local/bin/wifi-watchdog.sh
EOF
sudo tee /etc/systemd/system/wifi-watchdog.timer > /dev/null <<'EOF'
[Unit]
Description=Check Wi-Fi every minute
[Timer]
OnBootSec=1min
OnUnitActiveSec=1min
[Install]
WantedBy=timers.target
EOF

# Wi-Fi の省電力を切る（起動のたびに）
sudo tee /etc/systemd/system/wifi-powersave-off.service > /dev/null <<'EOF'
[Unit]
Description=Turn off Wi-Fi power saving
After=network-pre.target
[Service]
Type=oneshot
ExecStart=/usr/sbin/iw dev wlan0 set power_save off
[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now wifi-watchdog.timer > /dev/null
sudo systemctl enable wifi-powersave-off.service > /dev/null 2>&1 || true
sudo iw dev wlan0 set power_save off 2>/dev/null || true

echo
echo "保存済みの Wi-Fi（優先度の高い順）:"
for n in $(nmcli -t -f NAME,TYPE connection show | awk -F: '$2=="802-11-wireless"{print $1}'); do
  printf "  %-30s 優先度 %s\n" "$n" "$(nmcli -g connection.autoconnect-priority connection show "$n")"
done
echo
echo "自動起動の設定:"
for s in smile-detector smile-uploader wifi-watchdog.timer; do
  printf "  %-22s %s\n" "$s" "$(systemctl is-enabled "$s" 2>/dev/null || echo 未設定)"
done
