#!/usr/bin/env bash
# Troca o Wi-Fi do Pi entre a rede da escola (ponto de acesso) e a internet de casa.
#     sudo modo.sh escola   cria a rede ConectaSaberes, sem internet
#     sudo modo.sh casa     volta ao Wi-Fi de casa (para baixar canais e pacotes)
#     modo.sh               mostra o modo atual
# Trocar de modo derruba o SSH que passa pelo Wi-Fi. É esperado: reconecte na outra rede.
set -euo pipefail
SSID="${SSID:-ConectaSaberes}"

casa_con() {
  nmcli -t -f NAME,TYPE con show | awk -F: -v ap="$SSID" '$2=="802-11-wireless" && $1!=ap {print $1; exit}'
}

case "${1:-}" in
  escola)
    nmcli con modify "$SSID" connection.autoconnect yes connection.autoconnect-priority 100
    c="$(casa_con)"; [ -n "$c" ] && nmcli con modify "$c" connection.autoconnect no
    echo "ligando a rede $SSID em 2 s (o SSH pelo Wi-Fi de casa vai cair)…"
    nohup sh -c "sleep 2; nmcli con up '$SSID'" >/tmp/modo.log 2>&1 &
    ;;
  casa)
    c="$(casa_con)"
    [ -n "$c" ] || { echo "não há Wi-Fi de casa salvo; use: sudo nmcli dev wifi connect NOME password SENHA"; exit 1; }
    nmcli con modify "$SSID" connection.autoconnect no
    nmcli con modify "$c" connection.autoconnect yes
    echo "voltando para o Wi-Fi '$c' em 2 s (o SSH pela rede da escola vai cair)…"
    nohup sh -c "sleep 2; nmcli con down '$SSID'; nmcli con up '$c'" >/tmp/modo.log 2>&1 &
    ;;
  "")
    nmcli -t -f NAME,DEVICE con show --active | grep wlan0 || echo "wlan0 sem conexão"
    ;;
  *)
    echo "uso: sudo $0 escola|casa"; exit 2 ;;
esac
