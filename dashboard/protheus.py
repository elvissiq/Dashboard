"""Cliente da API zStampAPI do Protheus."""
from datetime import date

import requests

from .config import ENDPOINT_ZSTAMP


class ProtheusErro(Exception):
    pass


def consultar_tabela(url_raiz: str, usuario: str, senha: str, filial: str, tabela: str,
                     data_inicio: date, data_fim: date) -> dict:
    url = url_raiz.strip().rstrip("/") + ENDPOINT_ZSTAMP
    params = {
        "company": "",
        "branch": filial or "",
        "table": tabela,
        "data_inicio": data_inicio.strftime("%d/%m/%Y"),
        "data_fim": data_fim.strftime("%d/%m/%Y"),
    }
    r = requests.get(url, params=params, auth=(usuario, senha), timeout=30)
    if r.status_code == 401:
        raise ProtheusErro("Acesso negado: verifique usuário e senha do Protheus.")
    if r.status_code != 200:
        raise ProtheusErro(f"Erro HTTP {r.status_code} na tabela {tabela}.")
    dados = r.json() if r.text.strip() else {}
    if isinstance(dados, list):
        dados = dados[0] if dados else {}
    nome = None
    for chave in ("nome", "Nome", "NOME", "description", "desc"):
        if dados.get(chave):
            nome = str(dados[chave]).strip()
            break
    qtd = dados.get("quantidade") or dados.get("total") or 0
    return {"tabela": tabela, "nome": nome or tabela, "quantidade": int(qtd), "bruto": dados}
