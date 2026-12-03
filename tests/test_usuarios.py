import sqlite3
from datetime import date

from dashboard import db

SCHEMA_V1_CLIENTES = """
CREATE TABLE clientes (id INTEGER PRIMARY KEY AUTOINCREMENT, cnpj TEXT NOT NULL UNIQUE, razao_social TEXT,
  nome_fantasia TEXT NOT NULL, municipio TEXT, uf TEXT, url_raiz TEXT, usuario_api TEXT, filial TEXT,
  criado_por TEXT NOT NULL, criado_em TEXT NOT NULL);
"""


def test_registro_e_isolamento_por_usuario(tmp_path):
    c = str(tmp_path / "t.db")
    db.inicializar(c)
    assert db.registrar_acesso("a@x.com", "A", None, caminho=c) is True
    assert db.registrar_acesso("a@x.com", "A2", "f", caminho=c) is False

    ca = db.criar_cliente("11222333000181", "Acme A", "", "a@x.com", caminho=c)
    cb = db.criar_cliente("11222333000181", "Acme B", "", "b@x.com", caminho=c)  # mesmo CNPJ, outro dono
    assert [x["id"] for x in db.listar_clientes("a@x.com", caminho=c)] == [ca]
    assert db.obter_cliente(cb, "a@x.com", caminho=c) is None
    an = db.salvar_analise(cb, date(2026, 1, 1), date(2026, 1, 2), "", [], [], "b@x.com", caminho=c)
    db.excluir_analise(an, "a@x.com", caminho=c)  # não é dono: nada acontece
    assert len(db.listar_analises(cb, caminho=c)) == 1


def test_migracao_v1_preserva_analises(tmp_path):
    c = str(tmp_path / "v1.db")
    db.inicializar(c)
    con = sqlite3.connect(c)
    con.executescript("PRAGMA foreign_keys=OFF; DROP TABLE clientes;" + SCHEMA_V1_CLIENTES)
    con.execute("INSERT INTO clientes (cnpj, nome_fantasia, criado_por, criado_em) VALUES ('11222333000181','X','a@x.com','2026-01-01')")
    con.commit(); con.close()
    an = db.salvar_analise(1, date(2026, 1, 1), date(2026, 1, 2), "", [], [{"tabela": "SA1", "nome": "C", "quantidade": 3}], "a@x.com", caminho=c)

    db.inicializar(c)
    db.inicializar(c)  # idempotente
    assert db.obter_cliente(1, "a@x.com", caminho=c)["nome_fantasia"] == "X"
    assert db.listar_analises(1, caminho=c)[0]["id"] == an
    db.criar_cliente("11222333000181", "Y", "", "b@x.com", caminho=c)
    # depois da migração ainda dá para gravar análises (a FK não pode apontar para clientes_v1)
    db.salvar_analise(1, date(2026, 2, 1), date(2026, 2, 2), "", [], [], "a@x.com", caminho=c)


def test_repara_fk_quebrada_para_clientes_v1(tmp_path):
    """Bancos migrados pela versão antiga ficaram com analises.cliente_id -> clientes_v1."""
    c = str(tmp_path / "quebrado.db")
    db.inicializar(c)
    db.criar_cliente("11222333000181", "X", "", "a@x.com", caminho=c)
    con = sqlite3.connect(c)
    con.execute("PRAGMA writable_schema = ON")
    con.execute("UPDATE sqlite_master SET sql = replace(sql, 'REFERENCES clientes(id)', 'REFERENCES \"clientes_v1\"(id)') WHERE name = 'analises'")
    con.commit(); con.close()
    db.inicializar(c)
    an = db.salvar_analise(1, date(2026, 1, 1), date(2026, 1, 2), "", [], [{"tabela": "SA1", "nome": "C", "quantidade": 3}], "a@x.com", caminho=c)
    assert db.listar_analises(1, caminho=c)[0]["id"] == an
