#!/usr/bin/env bash
# M6 do protocolo (para a equipe): vazão do Wi-Fi da Central no modo escola.
# Antes: na Central, "sudo apt install iperf3" e "iperf3 -s -D"; o Mac ligado ao Wi-Fi ConectaSaberes.
#     testes/wifi.sh 1    (distância em metros; repita a 1, 5 e 10 m)
set -eu
D="${1:?uso: wifi.sh distancia_m}"
PASTA="$(cd "$(dirname "$0")" && pwd)/resultados"; mkdir -p "$PASTA"
ARQ="$PASTA/wifi-$(date +%Y%m%d-%H%M%S)-${D}m.json"
iperf3 -c 10.42.0.1 -t 10 -J > "$ARQ"
python3 - "$ARQ" "$D" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
mbps = d["end"]["sum_received"]["bits_per_second"] / 1e6
print("%s m: %.1f Mbit/s (arquivo %s)" % (sys.argv[2], mbps, sys.argv[1]))
PY
