#!/usr/bin/env bash
# Instala ou atualiza o Vital neste servidor (Ubuntu ou Debian com systemd).
# Pode correr as vezes que quiser: nunca apaga dados/ nem substitui um .env que já exista.
set -euo pipefail
pasta=$(cd "$(dirname "$0")" && pwd)
quem=$(id -un)
porta=8787
erro() { echo; echo "PARADO: $*" >&2; exit 1; }

[ "$quem" != root ] || erro "corra sem sudo, com o seu utilizador: bash instalar.sh"
case "$pasta$HOME" in *" "*) erro "o caminho da pasta não pode ter espaços: $pasta";; esac
command -v systemctl >/dev/null || erro "este servidor não tem systemd."
command -v python3 >/dev/null || erro "falta o Python 3: sudo apt install python3"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || erro "o Python tem de ser 3.10 ou mais recente."
if ! python3 -c 'import cryptography' 2>/dev/null; then
  echo "A instalar o que falta para as notificações..."
  sudo apt-get update -qq && sudo apt-get install -y -qq python3-cryptography tzdata
fi
command -v tailscale >/dev/null || erro "falta o Tailscale: curl -fsSL https://tailscale.com/install.sh | sh  e depois  sudo tailscale up"

if [ ! -f "$pasta/.env" ]; then
  estado=$(tailscale status --json) || erro "o Tailscale não está ligado: sudo tailscale up"
  nome=$(printf '%s' "$estado" | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')
  dono=$(printf '%s' "$estado" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("User",{}).get(str(d["Self"].get("UserID")),{}).get("LoginName",""))')
  case "$dono" in *@*) ;; *) read -r -p "Email com que entra no Tailscale: " dono ;; esac
  [ -n "$nome" ] && [ -n "$dono" ] || erro "não consegui saber o nome do servidor ou a sua conta no Tailscale."
  claude=$(command -v claude || true)
  [ -n "$claude" ] || { [ -x "$HOME/.local/bin/claude" ] && claude="$HOME/.local/bin/claude"; } || true
  (umask 077; printf 'VITAL_URL=https://%s\nVITAL_DONO=%s\nVITAL_CLAUDE=%s\nVITAL_FUSO=Europe/Lisbon\nVITAL_PORTA=%s\n' \
     "$nome" "$dono" "${claude:-claude}" "$porta" > "$pasta/.env")
fi
# O Claude pode ter sido instalado depois: acerta só essa linha.
atual=$(sed -nE 's/^VITAL_CLAUDE=//p' "$pasta/.env" | tail -1)
if [ ! -x "$atual" ]; then
  claude=$(command -v claude || true)
  [ -n "$claude" ] || { [ -x "$HOME/.local/bin/claude" ] && claude="$HOME/.local/bin/claude"; } || true
  [ -z "$claude" ] || sed -i "s|^VITAL_CLAUDE=.*|VITAL_CLAUDE=$claude|" "$pasta/.env"
fi
porta=$(sed -nE 's/^VITAL_PORTA=//p' "$pasta/.env" | tail -1); porta=${porta:-8787}
url=$(sed -nE 's/^VITAL_URL=//p' "$pasta/.env" | tail -1)

# Não passa por cima de outro site que o Tailscale já esteja a mostrar neste servidor.
servido=$(tailscale serve status 2>/dev/null || true)
if printf '%s' "$servido" | grep -q "proxy" && ! printf '%s' "$servido" | grep -q "127.0.0.1:$porta"; then
  erro "o Tailscale já está a mostrar outra aplicação neste servidor (veja: tailscale serve status)."
fi

# Outra cópia já instalada noutra pasta: mudar o serviço abria a app sem os dados.
servico=${VITAL_SERVICO:-/etc/systemd/system/vital.service}
if [ -f "$servico" ]; then
  antiga=$(sed -nE 's/^WorkingDirectory=//p' "$servico" | tail -1)
  [ "$antiga" = "$pasta" ] || erro "já há um Vital instalado em $antiga. Atualize essa pasta, ou apague primeiro $servico."
fi

mkdir -p "$pasta/dados" "$HOME/.claude" "$HOME/.cache"; chmod 700 "$pasta/dados"
sudo tee "$servico" >/dev/null <<FIM
[Unit]
Description=Vital - aplicação de saúde
After=network-online.target tailscaled.service
Wants=network-online.target

[Service]
User=$quem
WorkingDirectory=$pasta
ExecStart=$(command -v python3) -m vital
Restart=always
RestartSec=10
UMask=0077
MemoryMax=1500M
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=$pasta/dados -$HOME/.claude -$HOME/.claude.json -$HOME/.cache
InaccessiblePaths=-$HOME/.ssh
PrivateTmp=true

[Install]
WantedBy=multi-user.target
FIM
sudo systemctl daemon-reload
sudo systemctl enable -q vital
sudo systemctl restart vital
for _ in 1 2 3 4 5 6 7 8 9 10; do
  sleep 1
  python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:$porta/saude', timeout=3)" 2>/dev/null && ok=1 && break
done
[ "${ok:-}" = 1 ] || erro "o Vital não arrancou. Veja: sudo journalctl -u vital -n 30"
sudo tailscale serve --bg "$porta" || erro "o Tailscale não deixou abrir o endereço. Siga a ligação que ele mostrou acima (ativar HTTPS) e corra outra vez."

echo
echo "Feito. Abra no telemóvel e no computador (com o Tailscale ligado):  $url"
