"""Cliente da API zStampAPI do Protheus."""
from datetime import date

import requests

from .config import ENDPOINT_ZSTAMP


class ProtheusErro(Exception):
    pass


class EndpointNaoEncontrado(ProtheusErro):
    """O servidor respondeu, mas a API zStampAPI não existe nele (URL errada ou fonte não compilado)."""


def consultar_tabela(url_raiz: str, usuario: str, senha: str, filial: str, tabela: str,
                     data_inicio: date, data_fim: date, criar_campos: bool = False,
                     empresa: str = "") -> dict:
    url = url_raiz.strip().rstrip("/") + ENDPOINT_ZSTAMP
    params = {
        "company": empresa or "",
        "branch": filial or "",
        "table": tabela,
        "data_inicio": data_inicio.strftime("%d/%m/%Y"),
        "data_fim": data_fim.strftime("%d/%m/%Y"),
    }
    if criar_campos:
        params["criar"] = "S"
    # O REST do Protheus escolhe empresa/filial pelo cabeçalho tenantId. Sem ele, cada thread do
    # REST pode estar numa empresa diferente e devolver 403 "Usuário sem acesso a empresa/filial".
    headers = {"tenantId": f"{empresa},{filial or ''}"} if empresa else {}
    r = requests.get(url, params=params, headers=headers, auth=(usuario, senha), timeout=30)
    if r.status_code == 401:
        raise ProtheusErro("Acesso negado: usuário ou senha do Protheus inválidos. Confira na aba Conexão.")
    falha = _mensagem_fault(r)
    if r.status_code == 404 and not falha:
        raise EndpointNaoEncontrado(
            "O servidor do Protheus respondeu, mas a API zStampAPI não foi encontrada (HTTP 404). "
            "Confira se a URL raiz termina no caminho do REST (ex.: https://IP:PORTA/rest) "
            "e se o fonte zStampAPI.prw está compilado no ambiente REST desse cliente."
        )
    if r.status_code == 403 and "empresa" in (falha or "").lower():
        raise ProtheusErro(
            f"Acesso negado na tabela {tabela}: {falha} Confira o usuário e a senha e se esse usuário tem "
            "acesso à Empresa e à Filial informadas na aba Conexão."
        )
    if r.status_code != 200:
        detalhe = f": {falha}" if falha else "."
        raise ProtheusErro(f"Erro HTTP {r.status_code} na tabela {tabela}{detalhe}")
    try:
        dados = r.json() if r.text.strip() else {}
    except ValueError:
        raise ProtheusErro(f"Resposta inválida da API na tabela {tabela}.")
    if isinstance(dados, list):
        dados = dados[0] if dados else {}
    nome = None
    for chave in ("nome", "Nome", "NOME", "description", "desc"):
        if dados.get(chave):
            nome = str(dados[chave]).strip()
            break
    qtd = dados.get("quantidade") or dados.get("total") or 0
    inclusoes = dados.get("inclusoes")
    return {
        "tabela": tabela,
        "nome": nome or tabela,
        "quantidade": int(qtd),
        "inclusoes": int(inclusoes) if inclusoes is not None else None,
        # Versões antigas da API não mandam "auditoria": nelas a tabela sem S_T_A_M_P_ dá erro 500
        "auditoria": dados.get("auditoria", True) is not False,
        "campos_criados": bool(dados.get("campos_criados")),
        "mensagem": dados.get("mensagem") or "",
        "bruto": dados,
    }


def _mensagem_fault(r: requests.Response) -> str:
    """Mensagem do SetRestFault do Protheus ({"errorCode": .., "errorMessage": ..}), se houver."""
    try:
        corpo = r.json()
    except ValueError:
        return ""
    if isinstance(corpo, dict):
        return str(corpo.get("errorMessage") or corpo.get("message") or "")
    return ""
