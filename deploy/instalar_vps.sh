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
mkdir -p "$APP_DIR/data"

# 3. Python 3.12 + dependências via uv (não mexe no Python do sistema)
if ! command -v uv &>/dev/null && [ ! -x /usr/local/bin/uv ]; then
  curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin INSTALLER_NO_MODIFY_PATH=1 sh
fi
export UV_PYTHON_INSTALL_DIR=/opt/uv-python
/usr/local/bin/uv venv --python 3.12 --allow-existing "$APP_DIR/.venv"
/usr/local/bin/uv pip install --python "$APP_DIR/.venv/bin/python" -r "$APP_DIR/requirements.txt"

# 4. Arquivos de configuração (só cria se ainda não existirem)
[ -f /etc/dashboard.env ] || { cp "$APP_DIR/deploy/dashboard.env.example" /etc/dashboard.env; chmod 640 /etc/dashboard.env; NOVO=1; }
[ -f "$APP_DIR/.streamlit/secrets.toml" ] || { cp "$APP_DIR/deploy/secrets.toml.example" "$APP_DIR/.streamlit/secrets.toml"; NOVO=1; }
chmod 600 "$APP_DIR/.streamlit/secrets.toml"
chown -R dashboard:dashboard "$APP_DIR"

# 5. Serviço
cp "$APP_DIR/deploy/dashboard.service" /etc/systemd/system/dashboard.service
systemctl daemon-reload
systemctl enable dashboard >/dev/null

if [ "${NOVO:-0}" = 1 ]; then
  echo
  echo ">> Primeira instalação. Edite estes arquivos e depois rode: sudo systemctl restart dashboard"
  echo "   sudo nano /etc/dashboard.env"
  echo "   sudo nano $APP_DIR/.streamlit/secrets.toml"
else
  systemctl restart dashboard
  echo ">> Dashboard atualizado e reiniciado."
fi
