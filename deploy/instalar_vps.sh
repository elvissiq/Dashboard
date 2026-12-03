#!/usr/bin/env bash
# Instala ou atualiza o Dashboard na VPS (sem Docker).
# Uso: sudo bash deploy/instalar_vps.sh
set -euo pipefail

APP_DIR=/opt/dashboard
REPO=https://github.com/elvissiq/Dashboard.git
BRANCH=${BRANCH:-main}

[ "$(id -u)" -eq 0 ] || { echo "Execute com sudo."; exit 1; }

# 1. Usuário de sistema sem login
id dashboard &>/dev/null || useradd --system --create-home --home-dir /var/lib/dashboard --shell /usr/sbin/nologin dashboard

git config --global --add safe.directory "$APP_DIR" 2>/dev/null || true

# 2. Código
if [ -d "$APP_DIR/.git" ]; then
  git -C "$APP_DIR" fetch --depth 1 origin "$BRANCH"
  git -C "$APP_DIR" reset --hard FETCH_HEAD
else
  git clone --depth 1 --branch "$BRANCH" "$REPO" "$APP_DIR"
fi
mkdir -p "$APP_DIR/data" "$APP_DIR/.streamlit"

# 3. Python 3.12 + dependências via uv (não mexe no Python do sistema).
#    As telas em Angular já vêm compiladas em web/dist, então a VPS não precisa de Node.
if ! command -v uv &>/dev/null && [ ! -x /usr/local/bin/uv ]; then
  curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin INSTALLER_NO_MODIFY_PATH=1 sh
fi
export UV_PYTHON_INSTALL_DIR=/opt/uv-python
/usr/local/bin/uv venv --python 3.12 --allow-existing "$APP_DIR/.venv"
/usr/local/bin/uv pip install --python "$APP_DIR/.venv/bin/python" -r "$APP_DIR/requirements.txt"

# 4. Arquivos de configuração (só cria se ainda não existirem)
if [ ! -f /etc/dashboard.env ]; then
  cp "$APP_DIR/deploy/dashboard.env.example" /etc/dashboard.env
  chmod 640 /etc/dashboard.env
  if [ -t 0 ]; then
    read -rp "Restringir a estes e-mails (separados por vírgula, ou Enter para liberar qualquer conta Google): " EMAILS
    read -rp "Restringir a estes domínios (ex.: totvs.com.br, ou Enter para nenhum): " DOMINIOS
    sed -i "s|^ALLOWED_EMAILS=.*|ALLOWED_EMAILS=$EMAILS|; s|^ALLOWED_DOMAINS=.*|ALLOWED_DOMAINS=$DOMINIOS|" /etc/dashboard.env
  else
    NOVO=1
  fi
fi
SECRETS="$APP_DIR/.streamlit/secrets.toml"
if [ ! -f "$SECRETS" ]; then
  cp "$APP_DIR/deploy/secrets.toml.example" "$SECRETS"
  sed -i "s|TROQUE-POR-UM-VALOR-ALEATORIO-LONGO|$(openssl rand -hex 32)|" "$SECRETS"
fi
if grep -q COLE_AQUI_A_CHAVE_SECRETA "$SECRETS" && [ -t 0 ]; then
  read -rsp "Cole a chave secreta do cliente OAuth do Google (GOCSPX-...): " CS; echo
  [ -n "$CS" ] && sed -i "s|COLE_AQUI_A_CHAVE_SECRETA|$CS|" "$SECRETS"
fi
grep -q COLE_AQUI_A_CHAVE_SECRETA "$SECRETS" && NOVO=1
chmod 600 "$SECRETS"
chown -R dashboard:dashboard "$APP_DIR"

# 5. Serviço
cp "$APP_DIR/deploy/dashboard.service" /etc/systemd/system/dashboard.service
systemctl daemon-reload
systemctl enable dashboard >/dev/null

if [ "${NOVO:-0}" = 1 ]; then
  echo
  echo ">> Falta configurar. Edite o(s) arquivo(s) abaixo e depois rode: sudo systemctl restart dashboard"
  echo "   sudo nano /etc/dashboard.env                      (e-mails/domínios autorizados)"
  grep -q COLE_AQUI_A_CHAVE_SECRETA "$SECRETS" && echo "   sudo nano $SECRETS   (chave secreta do Google)"
else
  systemctl restart dashboard
  echo ">> Dashboard atualizado e reiniciado."
fi
true
