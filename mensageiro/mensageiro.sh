#!/usr/bin/env bash
# Mensageiro: leva o pacote de novidades até a Central e mede quanto tempo isso leva (H2).
# Roda no Mac agora e no segundo Raspberry Pi depois, sem mudança.
#
#   mensageiro.sh preparar
#       Em casa, com internet. Exporta para pacote/kolibri os canais listados em
#       pacote/kolibri/canais.txt (precisa do Kolibri instalado aqui) e mostra o tamanho do pacote.
#
#   mensageiro.sh entregar [usuario@10.42.0.1]
#       Já ligado ao Wi-Fi ConectaSaberes. Copia o pacote, aplica na Central e grava
#       uma linha em atualizacoes.csv. Opcional: DISTANCIA_M=10 mensageiro.sh entregar ...
#
# O pacote fica em ./pacote (ou na pasta de PACOTE):
#   pacote/conteudo/conteudo.json e pacote/conteudo/arquivos/...   (página inicial)
#   pacote/kolibri/canais.txt e o que o "preparar" exportou          (Kolibri, opcional)
set -euo pipefail

AQUI="$(cd "$(dirname "$0")" && pwd)"
PACOTE="${PACOTE:-$AQUI/pacote}"
CSV="${CSV:-$AQUI/atualizacoes.csv}"
agora() { python3 -c 'import time; print("%.2f" % time.time())'; }
dif() { python3 -c "print('%.1f' % ($2 - $1))"; }

preparar() {
  local canais="$PACOTE/kolibri/canais.txt"
  if [ -f "$canais" ]; then
    command -v kolibri >/dev/null || { echo "kolibri não está instalado aqui (pip install kolibri)"; exit 1; }
    while read -r canal _; do
      case "$canal" in ""|\#*) continue ;; esac
      echo "exportando canal $canal"
      kolibri manage exportchannel "$canal" "$PACOTE/kolibri"
      kolibri manage exportcontent "$canal" "$PACOTE/kolibri"
    done < "$canais"
  else
    echo "sem $canais: só a página inicial vai no pacote"
  fi
  [ -f "$PACOTE/conteudo/conteudo.json" ] || echo "AVISO: falta $PACOTE/conteudo/conteudo.json"
  echo "pacote: $(du -sh "$PACOTE" | cut -f1) em $PACOTE"
}

entregar() {
  local destino="${1:-${CENTRAL:-}}"
  [ -n "$destino" ] || { echo "uso: $0 entregar usuario@10.42.0.1   (ou defina CENTRAL)"; exit 2; }
  [ -d "$PACOTE" ] || { echo "não achei o pacote em $PACOTE"; exit 1; }

  echo "conferindo a conexão com $destino…"
  local ip_meu
  ip_meu=$(ssh -o ConnectTimeout=10 "$destino" 'echo ${SSH_CLIENT%% *}')

  local kb t0 t1 t2 saida bytes sinal
  kb=$(du -sk "$PACOTE" | cut -f1)
  t0=$(agora)
  saida=$(rsync -a --stats "$PACOTE/" "$destino:/srv/conecta/entrada/")
  t1=$(agora)
  ssh "$destino" "sudo /opt/conecta/central/aplicar.sh $ip_meu" | tee /tmp/mensageiro-aplicar.log
  t2=$(agora)

  bytes=$(printf '%s\n' "$saida" | sed -n 's/^Total transferred file size: \([0-9,.]*\).*/\1/p' | tr -d ',.' | head -1)
  sinal=$(sed -n 's/^sinal_dbm=//p' /tmp/mensageiro-aplicar.log | tail -1)

  [ -f "$CSV" ] || echo "data_hora,destino,distancia_m,pacote_kb,bytes_transferidos,s_copia,s_aplicar,s_total,sinal_dbm" > "$CSV"
  echo "$(date '+%Y-%m-%d %H:%M:%S'),$destino,${DISTANCIA_M:-},$kb,$bytes,$(dif "$t0" "$t1"),$(dif "$t1" "$t2"),$(dif "$t0" "$t2"),$sinal" >> "$CSV"

  echo
  echo "entregue: pacote de ${kb} KB, cópia $(dif "$t0" "$t1") s, aplicar $(dif "$t1" "$t2") s, total $(dif "$t0" "$t2") s, sinal ${sinal:-?} dBm"
  echo "registrado em $CSV"
}

case "${1:-}" in
  preparar) preparar ;;
  entregar) shift; entregar "$@" ;;
  *) sed -n '2,17p' "$0"; exit 2 ;;
esac
