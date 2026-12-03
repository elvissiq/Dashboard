"""Configuração da API: lê as credenciais do Google do mesmo secrets.toml usado antes pelo Streamlit."""
import os
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ARQ_SECRETS = Path(os.environ.get("DASHBOARD_SECRETS", RAIZ / ".streamlit" / "secrets.toml"))
DIR_WEB = Path(os.environ.get("DASHBOARD_WEB_DIR", RAIZ / "web" / "dist" / "web" / "browser"))

# Somente para testes locais sem Google. NUNCA defina isso na VPS.
DEV_LOGIN_EMAIL = os.environ.get("DEV_LOGIN_EMAIL", "").strip()


def carregar_auth() -> dict:
    if not ARQ_SECRETS.exists():
        return {}
    with open(ARQ_SECRETS, "rb") as f:
        return tomllib.load(f).get("auth", {})


AUTH = carregar_auth()
GOOGLE = AUTH.get("google", {})
REDIRECT_URI = AUTH.get("redirect_uri", "http://localhost:8501/oauth2callback")
COOKIE_SECRET = AUTH.get("cookie_secret") or os.environ.get("DASHBOARD_COOKIE_SECRET") or "dev-inseguro-troque"
HTTPS = REDIRECT_URI.startswith("https://")
