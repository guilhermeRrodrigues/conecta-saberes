#!/usr/bin/env bash
# Instala a Central no Raspberry Pi OS Lite 64-bit (Bookworm).
# Rode dentro da pasta do repositório copiada para o Pi:
#     sudo ./central/instalar.sh
# Pode rodar de novo: cada passo confere o que já existe.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
OPT=/opt/conecta
SRV=/srv/conecta
KOLIBRI_VENV=/opt/kolibri
SSID="${SSID:-ConectaSaberes}"
SENHA_WIFI="${SENHA_WIFI:-}"          # vazio = rede aberta
PIN_PROFESSOR="${PIN_PROFESSOR:-}"    # vazio = envio de aulas desligado
IP_CENTRAL=10.42.0.1

passo() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
aviso() { printf '\033[1;33mAVISO: %s\033[0m\n' "$*"; }

[ "$(id -u)" -eq 0 ] || { echo "rode com sudo"; exit 1; }
DONO="${SUDO_USER:-pi}"

passo "Conferindo o sistema"
. /etc/os-release
echo "sistema: $PRETTY_NAME · arquitetura: $(uname -m) · usuário: $DONO"
[ "$(uname -m)" = "aarch64" ] || aviso "não é 64-bit; o plano pede o Raspberry Pi OS Lite 64-bit"
[ "${VERSION_CODENAME:-}" = "bookworm" ] || aviso "não é Bookworm ($VERSION_CODENAME); o Kolibri pode não instalar"

passo "Pacotes"
apt-get update
apt-get install -y --no-install-recommends \
  nginx rsync iw espeak-ng lame python3-venv python3-pip sqlite3

passo "País do Wi-Fi (BR), necessário para o modo ponto de acesso"
raspi-config nonint do_wifi_country BR || aviso "não consegui definir o país; rode sudo raspi-config"

passo "Copiando o projeto para $OPT"
mkdir -p "$OPT"
rsync -a --delete --exclude .git --exclude __pycache__ "$REPO/" "$OPT/"
chmod +x "$OPT"/central/*.sh "$OPT"/mensageiro/*.sh

passo "Pastas de dados em $SRV"
id kolibri >/dev/null 2>&1 || useradd --system --home-dir "$SRV/kolibri" --shell /usr/sbin/nologin kolibri
mkdir -p "$SRV"/{www,conteudo,entrada,dados,kolibri,saida/aulas}
chown -R kolibri:kolibri "$SRV/kolibri"
chown -R "$DONO":"$DONO" "$SRV/www" "$SRV/conteudo" "$SRV/entrada" "$SRV/dados" "$SRV/saida"
if [ -n "$PIN_PROFESSOR" ]; then
  # guarda só o hash do PIN; o PIN nunca vai para o repositório
  printf '%s' "$PIN_PROFESSOR" | sha256sum | cut -d' ' -f1 > "$SRV/dados/pin-professor.sha256"
  chown "$DONO":"$DONO" "$SRV/dados/pin-professor.sha256"
  chmod 600 "$SRV/dados/pin-professor.sha256"
  echo "PIN do professor configurado (envio de aulas ligado)"
fi
if [ ! -f "$SRV/conteudo/conteudo.json" ]; then
  echo "conteúdo vazio: copiando o exemplo"
  rsync -a "$OPT/conteudo/" "$SRV/conteudo/"
  chown -R "$DONO":"$DONO" "$SRV/conteudo"
fi

passo "Kolibri em $KOLIBRI_VENV"
if [ ! -x "$KOLIBRI_VENV/bin/kolibri" ]; then
  python3 -m venv "$KOLIBRI_VENV"
  "$KOLIBRI_VENV/bin/pip" install --upgrade pip
  "$KOLIBRI_VENV/bin/pip" install "kolibri${KOLIBRI_VERSAO:+==$KOLIBRI_VERSAO}"
fi
echo "Kolibri $("$KOLIBRI_VENV/bin/pip" show kolibri | sed -n 's/^Version: //p')"

passo "Serviços (systemd)"
install -m 644 "$OPT/central/systemd/kolibri.service" /etc/systemd/system/
install -m 644 "$OPT/central/systemd/conecta-api.service" /etc/systemd/system/
sed "s/__DONO__/$DONO/" "$OPT/central/systemd/conecta-medir.service" > /etc/systemd/system/conecta-medir.service
sed -i "s/__DONO__/$DONO/" /etc/systemd/system/conecta-api.service
systemctl daemon-reload
systemctl enable --now kolibri.service conecta-api.service
# conecta-medir fica desligado; ligue para os testes: sudo systemctl start conecta-medir

passo "nginx"
install -m 644 "$OPT/central/nginx-conecta.conf" /etc/nginx/sites-available/conecta
ln -sf /etc/nginx/sites-available/conecta /etc/nginx/sites-enabled/conecta
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl enable --now nginx
systemctl reload nginx

passo "DNS da rede da escola: qualquer endereço leva à Central"
mkdir -p /etc/NetworkManager/dnsmasq-shared.d
install -m 644 "$OPT/central/dnsmasq-conecta.conf" /etc/NetworkManager/dnsmasq-shared.d/conecta.conf

passo "Rede Wi-Fi $SSID (criada desligada; ligue com: sudo $OPT/central/modo.sh escola)"
if ! nmcli -t -f NAME con show | grep -qx "$SSID"; then
  nmcli con add type wifi ifname wlan0 con-name "$SSID" autoconnect no ssid "$SSID" \
    802-11-wireless.mode ap 802-11-wireless.band bg 802-11-wireless.channel 6 \
    802-11-wireless.powersave 2 \
    ipv4.method shared ipv4.addresses "$IP_CENTRAL/24" ipv6.method disabled
fi
if [ -n "$SENHA_WIFI" ]; then
  # o chip do Pi só aceita WPA2 com CCMP no modo AP
  nmcli con modify "$SSID" wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$SENHA_WIFI" \
    wifi-sec.proto rsn wifi-sec.pairwise ccmp wifi-sec.group ccmp
else
  nmcli con modify "$SSID" remove wifi-sec 2>/dev/null || true
fi

passo "Gerando o site"
sudo -u "$DONO" python3 "$OPT/site/gerar.py" --conteudo "$SRV/conteudo" --saida "$SRV/www"

cat <<FIM

Pronto. Próximos passos:
  1. Ainda no Wi-Fi de casa, abra http://$(hostname).local:8080 e faça a configuração
     inicial do Kolibri. Marque a opção de acessar o conteúdo sem login e importe os canais.
  2. Confira a página inicial em http://$(hostname).local
  3. Ligue a rede da escola:   sudo $OPT/central/modo.sh escola
     (o SSH pelo Wi-Fi de casa cai; conecte o Mac em "$SSID" e use ssh $DONO@$IP_CENTRAL)
FIM
