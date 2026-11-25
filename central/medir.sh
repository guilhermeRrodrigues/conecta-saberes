#!/usr/bin/env bash
# Registra, a cada N segundos, o estado da Central num CSV. Serve para:
#   H1: quantos celulares ficam conectados ao mesmo tempo;
#   autonomia: no power bank, a última linha gravada marca quando o Pi desligou.
#     medir.sh [intervalo_s] [pasta]
set -u
INTERVALO="${1:-10}"
PASTA="${2:-/srv/conecta/dados}"
mkdir -p "$PASTA"
ARQ="$PASTA/medicao-$(date +%Y%m%d-%H%M%S).csv"
echo "data_hora,segundos_ligado,clientes_wifi,carga_1min,temp_c,throttled,mem_livre_mb,tx_bytes_wlan0" > "$ARQ"
echo "gravando em $ARQ a cada ${INTERVALO}s (Ctrl+C para parar)"
INICIO=$(date +%s)

while true; do
  agora=$(date +%s)
  clientes=$(iw dev wlan0 station dump 2>/dev/null | grep -c '^Station' || true)
  carga=$(cut -d' ' -f1 /proc/loadavg)
  temp=$(awk '{printf "%.1f", $1/1000}' /sys/class/thermal/thermal_zone0/temp 2>/dev/null || echo "")
  thr=$(vcgencmd get_throttled 2>/dev/null | cut -d= -f2 || echo "")
  mem=$(awk '/MemAvailable/ {printf "%d", $2/1024}' /proc/meminfo)
  tx=$(cat /sys/class/net/wlan0/statistics/tx_bytes 2>/dev/null || echo "")
  echo "$(date '+%Y-%m-%d %H:%M:%S'),$((agora - INICIO)),$clientes,$carga,$temp,$thr,$mem,$tx" >> "$ARQ"
  sync "$ARQ"   # se a bateria acabar, a última linha já está no cartão
  sleep "$INTERVALO"
done
