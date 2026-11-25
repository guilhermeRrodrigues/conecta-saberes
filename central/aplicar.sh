#!/usr/bin/env bash
# Roda na Central quando o Mensageiro termina de copiar o pacote para /srv/conecta/entrada.
# Aplica o conteúdo novo, importa canais do Kolibri e regenera o site.
# No fim, prepara saida/ para a volta do Mensageiro (painel de uso e medições).
#     sudo aplicar.sh [ip_do_mensageiro]
# A última linha da saída é "sinal_dbm=N" (ou vazio), lida pelo mensageiro.sh.
set -euo pipefail
SRV=/srv/conecta
ENTRADA="$SRV/entrada"
KOLIBRI="/opt/kolibri/bin/kolibri"
DONO="$(stat -c %U "$SRV/conteudo")"

if [ -d "$ENTRADA/conteudo" ]; then
  echo "conteúdo: aplicando"
  rsync -a "$ENTRADA/conteudo/" "$SRV/conteudo/"
  chown -R "$DONO":"$DONO" "$SRV/conteudo"
fi

if [ -f "$ENTRADA/kolibri/canais.txt" ]; then
  while read -r canal _; do
    case "$canal" in ""|\#*) continue ;; esac
    echo "kolibri: importando canal $canal"
    sudo -u kolibri env KOLIBRI_HOME="$SRV/kolibri" "$KOLIBRI" manage importchannel disk "$canal" "$ENTRADA/kolibri"
    sudo -u kolibri env KOLIBRI_HOME="$SRV/kolibri" "$KOLIBRI" manage importcontent disk "$canal" "$ENTRADA/kolibri"
  done < "$ENTRADA/kolibri/canais.txt"
fi

sudo -u "$DONO" python3 /opt/conecta/site/gerar.py --conteudo "$SRV/conteudo" --saida "$SRV/www"

# volta do Mensageiro: só contagens agregadas (sem IP, sem aluno) e as medições da Central.
# As aulas enviadas pelo professor já estão em saida/aulas (gravadas pela API).
ESCOLA="$(hostname)"
mkdir -p "$SRV/saida/aulas"
[ -f "$SRV/dados/uso.json" ] && cp "$SRV/dados/uso.json" "$SRV/saida/uso-$ESCOLA.json"
ultima=$(ls -t "$SRV"/dados/medicao-*.csv 2>/dev/null | head -1 || true)
[ -n "$ultima" ] && cp "$ultima" "$SRV/saida/"
chown -R "$DONO":"$DONO" "$SRV/saida"
echo "volta: $(find "$SRV/saida" -type f | wc -l) arquivos prontos em $SRV/saida"

# sinal com que a Central ouve o Mensageiro (para relacionar distância e tempo)
sinal=""
if [ -n "${1:-}" ]; then
  mac=$(ip neigh show "$1" | awk '{for (i=1;i<NF;i++) if ($i=="lladdr") print $(i+1)}' | head -1 || true)
  if [ -n "$mac" ]; then
    sinal=$(iw dev wlan0 station get "$mac" 2>/dev/null | awk '/signal:/ {print $2; exit}' || true)
  fi
fi
echo "sinal_dbm=$sinal"
