"""Persistência em SQLite: clientes, análises e itens das análises."""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    email          TEXT PRIMARY KEY,
    nome           TEXT,
    foto           TEXT,
    tema           TEXT NOT NULL DEFAULT 'Sistema',     -- Sistema, Claro ou Escuro
    criado_em      TEXT NOT NULL,
    ultimo_acesso  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS clientes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    cnpj          TEXT NOT NULL,
    razao_social  TEXT,
    nome_fantasia TEXT NOT NULL,
    municipio     TEXT,
    uf            TEXT,
    url_raiz      TEXT,
    usuario_api   TEXT,
    filial        TEXT,
    criado_por    TEXT NOT NULL,          -- e-mail do dono do cadastro
    criado_em     TEXT NOT NULL,
    UNIQUE (criado_por, cnpj)
);
CREATE TABLE IF NOT EXISTS analises (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id   INTEGER NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
    descricao    TEXT,
    data_inicio  TEXT NOT NULL,
    data_fim     TEXT NOT NULL,
    filial       TEXT,
    modulos      TEXT NOT NULL,
    criado_por   TEXT NOT NULL,
    criado_em    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS analise_itens (
    analise_id  INTEGER NOT NULL REFERENCES analises(id) ON DELETE CASCADE,
    tabela      TEXT NOT NULL,
    nome        TEXT,
    quantidade  INTEGER NOT NULL,
    inclusoes   INTEGER,
    PRIMARY KEY (analise_id, tabela)
);
CREATE INDEX IF NOT EXISTS idx_analises_cliente ON analises(cliente_id, criado_em);
"""


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def conectar(caminho: str | None = None):
    caminho = caminho or DB_PATH
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    con = sqlite3.connect(caminho)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def _sql_tabela_clientes() -> str:
    inicio = SCHEMA.index("CREATE TABLE IF NOT EXISTS clientes")
    fim = SCHEMA.index("CREATE TABLE IF NOT EXISTS analises")
    return SCHEMA[inicio:fim].replace("IF NOT EXISTS ", "")


def _migrar(con: sqlite3.Connection) -> None:
    """Versão 1 tinha CNPJ único global. Agora o CNPJ é único por usuário (cada um tem os seus clientes)."""
    r = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='clientes'").fetchone()
    if not r or "UNIQUE (criado_por, cnpj)" in r[0]:
        return
    con.commit()
    con.execute("PRAGMA foreign_keys = OFF")  # evita apagar as análises ao recriar a tabela
    # Sem isso o SQLite reescreve a FK de analises para apontar para clientes_v1
    con.execute("PRAGMA legacy_alter_table = ON")
    con.executescript(
        "BEGIN; ALTER TABLE clientes RENAME TO clientes_v1;"
        + _sql_tabela_clientes()
        + """INSERT INTO clientes SELECT id, cnpj, razao_social, nome_fantasia, municipio, uf, url_raiz,
                                         usuario_api, filial, criado_por, criado_em FROM clientes_v1;
             DROP TABLE clientes_v1; COMMIT;"""
    )
    con.execute("PRAGMA legacy_alter_table = OFF")
    con.execute("PRAGMA foreign_keys = ON")


def _reparar_fk_analises(con: sqlite3.Connection) -> None:
    """Bancos migrados pela versão anterior ficaram com analises.cliente_id apontando para clientes_v1
    (tabela que não existe mais), e aí nenhuma análise nova podia ser gravada. Recria a tabela certa."""
    r = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='analises'").fetchone()
    if not r or "clientes_v1" not in r[0]:
        return
    inicio = SCHEMA.index("CREATE TABLE IF NOT EXISTS analises")
    fim = SCHEMA.index("CREATE TABLE IF NOT EXISTS analise_itens")
    criar = SCHEMA[inicio:fim].replace("IF NOT EXISTS ", "")
    colunas = "id, cliente_id, descricao, data_inicio, data_fim, filial, modulos, criado_por, criado_em"
    con.commit()
    con.execute("PRAGMA foreign_keys = OFF")
    con.execute("PRAGMA legacy_alter_table = ON")  # não deixa o SQLite mexer na FK de analise_itens
    con.executescript(
        "BEGIN; ALTER TABLE analises RENAME TO analises_quebrada;"
        + criar
        + f"INSERT INTO analises ({colunas}) SELECT {colunas} FROM analises_quebrada;"
        + "DROP TABLE analises_quebrada; COMMIT;"
    )
    con.execute("PRAGMA legacy_alter_table = OFF")
    con.execute("PRAGMA foreign_keys = ON")


def inicializar(caminho: str | None = None) -> None:
    with conectar(caminho) as con:
        _migrar(con)
        _reparar_fk_analises(con)
        con.executescript(SCHEMA)
        colunas = {r[1] for r in con.execute("PRAGMA table_info(usuarios)")}
        if "tema" not in colunas:
            con.execute("ALTER TABLE usuarios ADD COLUMN tema TEXT NOT NULL DEFAULT 'Sistema'")
        if "empresa" not in {r[1] for r in con.execute("PRAGMA table_info(clientes)")}:
            con.execute("ALTER TABLE clientes ADD COLUMN empresa TEXT")
        if "senha_cripto" not in {r[1] for r in con.execute("PRAGMA table_info(clientes)")}:
            con.execute("ALTER TABLE clientes ADD COLUMN senha_cripto TEXT")
        if "inclusoes" not in {r[1] for r in con.execute("PRAGMA table_info(analise_itens)")}:
            con.execute("ALTER TABLE analise_itens ADD COLUMN inclusoes INTEGER")


def obter_tema(email: str, caminho: str | None = None) -> str:
    with conectar(caminho) as con:
        r = con.execute("SELECT tema FROM usuarios WHERE email = ?", (email,)).fetchone()
        return r[0] if r else "Sistema"


def salvar_tema(email: str, tema: str, caminho: str | None = None) -> None:
    with conectar(caminho) as con:
        con.execute("UPDATE usuarios SET tema = ? WHERE email = ?", (tema, email))


# ---------------------------------------------------------------- usuários
def registrar_acesso(email: str, nome: str | None, foto: str | None, caminho: str | None = None) -> bool:
    """Cria a conta do usuário no primeiro login com os dados do Google. Retorna True se for novo."""
    agora = _agora()
    with conectar(caminho) as con:
        novo = con.execute("SELECT 1 FROM usuarios WHERE email = ?", (email,)).fetchone() is None
        con.execute(
            """INSERT INTO usuarios (email, nome, foto, criado_em, ultimo_acesso) VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(email) DO UPDATE SET nome = excluded.nome, foto = excluded.foto,
                                                ultimo_acesso = excluded.ultimo_acesso""",
            (email, nome, foto, agora, agora),
        )
        return novo


# ---------------------------------------------------------------- clientes
def listar_clientes(dono: str, busca: str = "", caminho: str | None = None) -> list[dict]:
    sql = """
        SELECT c.*, COUNT(a.id) AS total_analises, MAX(a.criado_em) AS ultima_analise
        FROM clientes c LEFT JOIN analises a ON a.cliente_id = c.id
        WHERE c.criado_por = ? AND (? = '' OR c.nome_fantasia LIKE ? OR c.razao_social LIKE ? OR c.cnpj LIKE ?)
        GROUP BY c.id ORDER BY c.nome_fantasia COLLATE NOCASE
    """
    termo = f"%{busca.strip()}%"
    with conectar(caminho) as con:
        return [dict(r) for r in con.execute(sql, (dono, busca.strip(), termo, termo, termo))]


def obter_cliente(cliente_id: int, dono: str, caminho: str | None = None) -> dict | None:
    with conectar(caminho) as con:
        r = con.execute("SELECT * FROM clientes WHERE id = ? AND criado_por = ?", (cliente_id, dono)).fetchone()
        return dict(r) if r else None


def obter_cliente_por_cnpj(cnpj: str, dono: str, caminho: str | None = None) -> dict | None:
    with conectar(caminho) as con:
        r = con.execute("SELECT * FROM clientes WHERE cnpj = ? AND criado_por = ?", (cnpj, dono)).fetchone()
        return dict(r) if r else None


def criar_cliente(cnpj: str, nome_fantasia: str, razao_social: str, criado_por: str,
                  municipio: str = "", uf: str = "", caminho: str | None = None) -> int:
    with conectar(caminho) as con:
        cur = con.execute(
            """INSERT INTO clientes (cnpj, razao_social, nome_fantasia, municipio, uf, criado_por, criado_em)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (cnpj, razao_social, nome_fantasia, municipio, uf, criado_por, _agora()),
        )
        return cur.lastrowid


def atualizar_conexao(cliente_id: int, url_raiz: str, usuario_api: str, filial: str,
                      empresa: str = "", senha_cripto: str | None = None, caminho: str | None = None) -> None:
    """Guarda a conexão do cliente. A senha chega já criptografada; None mantém a que estava salva."""
    with conectar(caminho) as con:
        con.execute("UPDATE clientes SET url_raiz = ?, usuario_api = ?, filial = ?, empresa = ? WHERE id = ?",
                    (url_raiz, usuario_api, filial, empresa, cliente_id))
        if senha_cripto is not None:
            con.execute("UPDATE clientes SET senha_cripto = ? WHERE id = ?", (senha_cripto, cliente_id))


def excluir_cliente(cliente_id: int, dono: str, caminho: str | None = None) -> None:
    with conectar(caminho) as con:
        con.execute("DELETE FROM clientes WHERE id = ? AND criado_por = ?", (cliente_id, dono))


# ---------------------------------------------------------------- análises
def salvar_analise(cliente_id: int, data_inicio: date, data_fim: date, filial: str,
                   modulos: list[str], itens: list[dict], criado_por: str,
                   descricao: str = "", caminho: str | None = None) -> int:
    with conectar(caminho) as con:
        cur = con.execute(
            """INSERT INTO analises (cliente_id, descricao, data_inicio, data_fim, filial, modulos, criado_por, criado_em)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (cliente_id, descricao, data_inicio.isoformat(), data_fim.isoformat(), filial,
             json.dumps(modulos, ensure_ascii=False), criado_por, _agora()),
        )
        analise_id = cur.lastrowid
        con.executemany(
            "INSERT INTO analise_itens (analise_id, tabela, nome, quantidade, inclusoes) VALUES (?, ?, ?, ?, ?)",
            [(analise_id, i["tabela"], i["nome"], int(i["quantidade"]), i.get("inclusoes")) for i in itens],
        )
        return analise_id


def listar_analises(cliente_id: int, caminho: str | None = None) -> list[dict]:
    sql = """
        SELECT a.*, COALESCE(SUM(i.quantidade), 0) AS total_registros, COUNT(i.tabela) AS total_tabelas
        FROM analises a LEFT JOIN analise_itens i ON i.analise_id = a.id
        WHERE a.cliente_id = ? GROUP BY a.id ORDER BY a.criado_em DESC, a.id DESC
    """
    with conectar(caminho) as con:
        linhas = [dict(r) for r in con.execute(sql, (cliente_id,))]
    for l in linhas:
        l["modulos"] = json.loads(l["modulos"])
    return linhas


def itens_das_analises(analise_ids: list[int], caminho: str | None = None) -> list[dict]:
    if not analise_ids:
        return []
    marcadores = ",".join("?" * len(analise_ids))
    sql = f"""
        SELECT i.analise_id, i.tabela, i.nome, i.quantidade, i.inclusoes, a.criado_em, a.data_inicio, a.data_fim, a.descricao
        FROM analise_itens i JOIN analises a ON a.id = i.analise_id
        WHERE i.analise_id IN ({marcadores}) ORDER BY a.criado_em, i.tabela
    """
    with conectar(caminho) as con:
        return [dict(r) for r in con.execute(sql, list(analise_ids))]


def excluir_analise(analise_id: int, dono: str, caminho: str | None = None) -> None:
    with conectar(caminho) as con:
        con.execute("""DELETE FROM analises WHERE id = ?
                       AND cliente_id IN (SELECT id FROM clientes WHERE criado_por = ?)""", (analise_id, dono))
