"""Configurações centrais do Dashboard."""
import os

# Módulos do Protheus e as tabelas consultadas em cada um
MAPA_MODULOS = {
    "Compras": ["SA2", "SA5", "SY1", "SAH", "SC1", "SC7", "SC8", "SF1"],
    "Estoque": ["SB1", "SBM", "NNR", "SB5", "SAH", "SBF"],
    "Faturamento": ["SA1", "SF4", "SE4", "SA3"],
    "Financeiro": ["SA6", "SED", "SEB", "SEC", "SEE"],
    "Contábil": ["CT1", "CTH", "CTJ", "CTM", "CTL"],
    "Fiscal": ["SF4", "SFB", "SFA", "SYD", "SFE"],
    "Loja": ["SLB", "SLR", "SLV", "ST9", "SLG"],
    "Ativo Fixo": ["SN1", "SN2", "SN0", "SNG"],
    "Gestão de Contratos": ["CN1", "CNB", "CNC", "CND"],
    "PCP": ["SH1", "SG1", "SH3", "SH4", "SHB"],
}

ENDPOINT_ZSTAMP = "/api/retail/v1/zStampAPI"

# Caminho do banco SQLite (no Docker fica no volume /data)
DB_PATH = os.environ.get("DASHBOARD_DB_PATH", os.path.join(os.path.dirname(__file__), "..", "data", "dashboard.db"))


def _lista_env(nome: str) -> list[str]:
    return [x.strip().lower() for x in os.environ.get(nome, "").split(",") if x.strip()]


# Quem pode entrar. Se as duas listas estiverem vazias, qualquer conta Google entra.
ALLOWED_EMAILS = _lista_env("ALLOWED_EMAILS")
ALLOWED_DOMAINS = _lista_env("ALLOWED_DOMAINS")


def email_autorizado(email: str | None) -> bool:
    if not email:
        return False
    email = email.strip().lower()
    if not ALLOWED_EMAILS and not ALLOWED_DOMAINS:
        return True
    if email in ALLOWED_EMAILS:
        return True
    dominio = email.rsplit("@", 1)[-1]
    return dominio in ALLOWED_DOMAINS
