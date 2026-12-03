from dashboard.config import MAPA_MODULOS
import importlib
import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def cliente_api(tmp_path, monkeypatch):
    monkeypatch.setenv("DEV_LOGIN_EMAIL", "dev@exemplo.com")
    monkeypatch.setenv("DASHBOARD_SECRETS", str(tmp_path / "nao-existe.toml"))
    monkeypatch.setenv("DASHBOARD_DB_PATH", str(tmp_path / "api.db"))
    from dashboard import config, db
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "api.db"))
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "api.db"), raising=False)
    from api import settings
    importlib.reload(settings)
    from api import main
    importlib.reload(main)

    def falso(url, usuario, senha, filial, tabela, ini, fim, criar=False, empresa=""):
        semaud = tabela == "SAH" and not criar
        return {"tabela": tabela, "nome": "T " + tabela, "quantidade": 0 if semaud else 10,
                "inclusoes": 3, "auditoria": not semaud, "campos_criados": tabela == "SAH" and criar,
                "mensagem": "sem campos" if semaud else "", "bruto": {}}

    monkeypatch.setattr(main, "consultar_tabela", falso)
    return TestClient(main.app)


def test_fluxo_completo(cliente_api, monkeypatch):
    c = cliente_api
    assert c.get("/api/me").json()["email"] == "dev@exemplo.com"
    assert c.get("/api/cnpj/11222333000180").status_code == 400

    r = c.post("/api/clientes", json={"cnpj": "11.222.333/0001-81", "nome_fantasia": "Acme"})
    assert r.status_code == 200, r.text
    cid = r.json()["id"]
    assert c.post("/api/clientes", json={"cnpj": "11222333000181", "nome_fantasia": "X"}).status_code == 409
    assert c.get("/api/cnpj/11222333000181").json()["existente"]["id"] == cid
    assert len(c.get("/api/clientes?busca=acm").json()) == 1

    corpo = {"url_raiz": "http://x/rest", "usuario": "a", "senha": "b", "data_inicio": "2026-01-01",
             "data_fim": "2026-01-31", "modulos": ["Compras"]}
    r1 = c.post(f"/api/clientes/{cid}/analises", json=corpo).json()
    assert [s["tabela"] for s in r1["sem_auditoria"]] == ["SAH"]
    r2 = c.post(f"/api/clientes/{cid}/analises", json={**corpo, "criar_campos": True}).json()
    assert [s["tabela"] for s in r2["criadas"]] == ["SAH"]

    lista = c.get(f"/api/clientes/{cid}/analises").json()
    assert len(lista) == 2 and lista[0]["rotulo"]
    comp = c.get(f"/api/clientes/{cid}/comparacao?ids={r1['analise_id']},{r2['analise_id']}").json()
    n = len(MAPA_MODULOS["Compras"])
    assert comp["total_base"] == 10 * (n - 1) and comp["total_comparada"] == 10 * n
    sah = next(v for v in comp["variacao"] if "SAH" in v["tabela"])
    assert sah["base"] is None and sah["comparada"] == 10

    t = c.post(f"/api/clientes/{cid}/conexao/testar", json={"url_raiz": "http://x/rest", "usuario": "a",
                                                           "senha": "b", "empresa": "01", "filial": "0101"}).json()
    assert t["ok"] and c.get(f"/api/clientes/{cid}").json()["empresa"] == "01"
    cli = c.get(f"/api/clientes/{cid}").json()
    assert cli["senha_salva"] is True and "senha_cripto" not in cli
    # sem senha no pedido, usa a salva
    sem = {k: v for k, v in corpo.items() if k != "senha"}
    assert c.post(f"/api/clientes/{cid}/analises", json=sem).status_code == 200

    assert c.put("/api/me/tema", json={"tema": "Escuro"}).json()["tema"] == "Escuro"
    assert c.get("/api/me").json()["tema"] == "Escuro"
    assert c.delete(f"/api/clientes/{cid}/analises/{r1['analise_id']}").status_code == 200
    assert c.delete(f"/api/clientes/{cid}").status_code == 200
    assert c.get(f"/api/clientes/{cid}").status_code == 404


def test_sem_login_retorna_401(cliente_api, monkeypatch):
    from api import main, settings
    monkeypatch.setattr(settings, "DEV_LOGIN_EMAIL", "")
    assert cliente_api.get("/api/me").status_code == 401
    assert cliente_api.get("/api/clientes").status_code == 401
