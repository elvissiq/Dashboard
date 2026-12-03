"""Validação de CNPJ (numérico e alfanumérico) e consulta de dados públicos."""
import re

import requests

_PESOS_1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
_PESOS_2 = [6] + _PESOS_1


def limpar(cnpj: str) -> str:
    """Remove máscara. Mantém letras para suportar o CNPJ alfanumérico (2026+)."""
    return re.sub(r"[^0-9A-Z]", "", (cnpj or "").upper())


def _dv(base: str, pesos: list[int]) -> str:
    soma = sum((ord(c) - 48) * p for c, p in zip(base, pesos))
    resto = soma % 11
    return "0" if resto < 2 else str(11 - resto)


def validar(cnpj: str) -> bool:
    c = limpar(cnpj)
    if not re.fullmatch(r"[0-9A-Z]{12}[0-9]{2}", c):
        return False
    if len(set(c)) == 1:
        return False
    d1 = _dv(c[:12], _PESOS_1)
    d2 = _dv(c[:12] + d1, _PESOS_2)
    return c[12:] == d1 + d2


def formatar(cnpj: str) -> str:
    c = limpar(cnpj)
    if len(c) != 14:
        return cnpj
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}"


class ConsultaCNPJErro(Exception):
    pass


def _brasilapi(c: str) -> dict:
    r = requests.get(f"https://brasilapi.com.br/api/cnpj/v1/{c}", timeout=15)
    if r.status_code == 404:
        raise ConsultaCNPJErro("CNPJ não encontrado na Receita.")
    r.raise_for_status()
    d = r.json()
    return {
        "razao_social": d.get("razao_social") or "",
        "nome_fantasia": d.get("nome_fantasia") or "",
        "situacao": d.get("descricao_situacao_cadastral") or "",
        "municipio": d.get("municipio") or "",
        "uf": d.get("uf") or "",
    }


def _cnpjws(c: str) -> dict:
    r = requests.get(f"https://publica.cnpj.ws/cnpj/{c}", timeout=15)
    if r.status_code == 404:
        raise ConsultaCNPJErro("CNPJ não encontrado na Receita.")
    r.raise_for_status()
    d = r.json()
    est = d.get("estabelecimento") or {}
    return {
        "razao_social": d.get("razao_social") or "",
        "nome_fantasia": est.get("nome_fantasia") or "",
        "situacao": est.get("situacao_cadastral") or "",
        "municipio": (est.get("cidade") or {}).get("nome") or "",
        "uf": (est.get("estado") or {}).get("sigla") or "",
    }


def consultar(cnpj: str) -> dict:
    """Consulta os dados públicos do CNPJ (BrasilAPI, com CNPJ.ws como reserva)."""
    c = limpar(cnpj)
    if not validar(c):
        raise ConsultaCNPJErro("CNPJ inválido.")
    for fonte in (_brasilapi, _cnpjws):
        try:
            dados = fonte(c)
            dados["cnpj"] = c
            return dados
        except ConsultaCNPJErro:
            raise
        except Exception:  # rede fora do ar, limite de requisições, etc.
            continue
    raise ConsultaCNPJErro("Não foi possível consultar a Receita agora. Tente de novo em instantes ou preencha o nome manualmente.")
