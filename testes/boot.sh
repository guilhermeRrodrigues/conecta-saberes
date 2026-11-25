#!/usr/bin/env bash
# M3 do protocolo: tempo da tomada (reboot) até a página inicial responder.
#     testes/boot.sh central@central.local [repeticoes]
set -u
DEST="${1:?uso: boot.sh usuario@central.local [repeticoes]}"; N="${2:-3}"
HOST="${DEST#*@}"
PASTA="$(cd "$(dirname "$0")" && pwd)/resultados"; mkdir -p "$PASTA"
ARQ="$PASTA/boot-$(date +%Y%m%d-%H%M%S).csv"
echo "repeticao,s_ate_cair,s_ate_http_200" > "$ARQ"
for i in $(seq 1 "$N"); do
  ssh -o ConnectTimeout=10 "$DEST" 'sudo systemctl reboot' >/dev/null 2>&1 || true
  t0=$(python3 -c 'import time; print(time.time())')
  while curl -s -o /dev/null -m 1 "http://$HOST/"; do sleep 0.5; done   # espera cair
  t1=$(python3 -c 'import time; print(time.time())')
  until [ "$(curl -s -o /dev/null -m 2 -w '%{http_code}' "http://$HOST/")" = "200" ]; do sleep 1; done
  t2=$(python3 -c 'import time; print(time.time())')
  linha=$(python3 -c "print('%d,%.1f,%.1f' % ($i, $t1-$t0, $t2-$t0))")
  echo "$linha" | tee -a "$ARQ"
  sleep 20   # deixa o Kolibri terminar de subir antes da próxima
done
echo "registrado em $ARQ"
