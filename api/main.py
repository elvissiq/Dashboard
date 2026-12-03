"""API do Dashboard Controle de Uso (FastAPI) + entrega da interface Angular."""
import logging
from datetime import date

from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field
from starlette.middleware.sessions import SessionMiddleware

from dashboard import cnpj as cnpj_util
from dashboard import db
from dashboard.comparacao import diferenca, matriz, rotulo_analise
from dashboard.config import MAPA_MODULOS, email_autorizado
from dashboard.protheus import EndpointNaoEncontrado, ProtheusErro, consultar_tabela

from . import settings
from .cripto import abrir, fechar

app = FastAPI(title="Dashboard Controle de Uso", docs_url=None, redoc_url=None)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.COOKIE_SECRET,
    session_cookie="dashboard_sessao",
    max_age=30 * 24 * 3600,
    same_site="lax",
    https_only=settings.HTTPS,
)

oauth = OAuth()
if settings.GOOGLE.get("client_id"):
    oauth.register(
        "google",
        client_id=settings.GOOGLE["client_id"],
        client_secret=settings.GOOGLE.get("client_secret"),
        server_metadata_url=settings.GOOGLE.get(
            "server_metadata_url", "https://accounts.google.com/.well-known/openid-configuration"
        ),
        client_kwargs={"scope": "openid email profile"},
    )

db.inicializar()
log = logging.getLogger("dashboard")


@app.exception_handler(Exception)
async def erro_inesperado(request: Request, exc: Exception):
    """Erro não tratado: registra o traceback no journal e devolve a mensagem para a tela."""
    log.exception("Erro em %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": f"Erro interno: {type(exc).__name__}: {exc}"})


# ------------------------------------------------------------------ autenticação
def usuario_atual(request: Request) -> dict:
    if settings.DEV_LOGIN_EMAIL:
        u = {"email": settings.DEV_LOGIN_EMAIL, "nome": settings.DEV_LOGIN_EMAIL.split("@")[0], "foto": None}
        db.registrar_acesso(u["email"], u["nome"], None)
        return u
    u = request.session.get("usuario")
    if not u:
        raise HTTPException(401, "Faça login.")
    return u


@app.get("/api/auth/login")
async def login(request: Request):
    if not settings.GOOGLE.get("client_id"):
        raise HTTPException(500, "Login Google não configurado (secrets.toml).")
    return await oauth.google.authorize_redirect(request, settings.REDIRECT_URI, prompt="select_account")


@app.get("/oauth2callback")
async def callback(request: Request):
    try:
        token = await oauth.google.authorize_access_token(request)
    except OAuthError as e:
        return RedirectResponse(f"/login?erro={e.error}")
    info = token.get("userinfo") or {}
    email = (info.get("email") or "").lower()
    if not email or info.get("email_verified") is False or not email_autorizado(email):
        return RedirectResponse("/login?erro=nao_autorizado")
    novo = db.registrar_acesso(email, info.get("name"), info.get("picture"))
    request.session["usuario"] = {"email": email, "nome": info.get("name") or email, "foto": info.get("picture")}
    return RedirectResponse("/clientes?bemvindo=1" if novo else "/clientes")


@app.post("/api/auth/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


@app.get("/api/me")
def me(u: dict = Depends(usuario_atual)):
    return {**u, "tema": db.obter_tema(u["email"])}


class Tema(BaseModel):
    tema: str = Field(pattern="^(Sistema|Claro|Escuro)$")


@app.put("/api/me/tema")
def salvar_tema(dados: Tema, u: dict = Depends(usuario_atual)):
    db.salvar_tema(u["email"], dados.tema)
    return {"tema": dados.tema}


# ------------------------------------------------------------------ clientes
@app.get("/api/modulos")
def modulos(_: dict = Depends(usuario_atual)):
    return [{"nome": m, "tabelas": t} for m, t in MAPA_MODULOS.items()]


@app.get("/api/clientes")
def listar_clientes(busca: str = "", u: dict = Depends(usuario_atual)):
    termo = cnpj_util.limpar(busca) if busca and cnpj_util.limpar(busca).isdigit() else busca
    return [_cliente_json(c) for c in db.listar_clientes(u["email"], termo)]


@app.get("/api/cnpj/{cnpj}")
def consultar_cnpj(cnpj: str, u: dict = Depends(usuario_atual)):
    c = cnpj_util.limpar(cnpj)
    if not cnpj_util.validar(c):
        raise HTTPException(400, "CNPJ inválido. Confira os dígitos.")
    if existente := db.obter_cliente_por_cnpj(c, u["email"]):
        return {"existente": _cliente_json(existente)}
    try:
        dados = cnpj_util.consultar(c)
        return {"dados": {**dados, "cnpj_formatado": cnpj_util.formatar(c)}}
    except cnpj_util.ConsultaCNPJErro as e:
        return {"dados": {"cnpj": c, "cnpj_formatado": cnpj_util.formatar(c), "razao_social": "",
                          "nome_fantasia": "", "situacao": "", "municipio": "", "uf": ""},
                "aviso": str(e)}


class NovoCliente(BaseModel):
    cnpj: str
    nome_fantasia: str = Field(min_length=1, max_length=200)
    razao_social: str = ""
    municipio: str = ""
    uf: str = ""


@app.post("/api/clientes")
def criar_cliente(dados: NovoCliente, u: dict = Depends(usuario_atual)):
    c = cnpj_util.limpar(dados.cnpj)
    if not cnpj_util.validar(c):
        raise HTTPException(400, "CNPJ inválido.")
    if db.obter_cliente_por_cnpj(c, u["email"]):
        raise HTTPException(409, "Este CNPJ já está cadastrado.")
    novo = db.criar_cliente(c, dados.nome_fantasia.strip(), dados.razao_social, u["email"], dados.municipio, dados.uf)
    return _cliente_json(db.obter_cliente(novo, u["email"]))


@app.get("/api/clientes/{cliente_id}")
def obter_cliente(cliente_id: int, u: dict = Depends(usuario_atual)):
    return _cliente_json(_cliente_ou_404(cliente_id, u))


@app.delete("/api/clientes/{cliente_id}")
def excluir_cliente(cliente_id: int, u: dict = Depends(usuario_atual)):
    _cliente_ou_404(cliente_id, u)
    db.excluir_cliente(cliente_id, u["email"])
    return {"ok": True}


# ------------------------------------------------------------------ análises
@app.get("/api/clientes/{cliente_id}/analises")
def listar_analises(cliente_id: int, u: dict = Depends(usuario_atual)):
    _cliente_ou_404(cliente_id, u)
    return [{**a, "rotulo": rotulo_analise(a)} for a in db.listar_analises(cliente_id)]


@app.get("/api/clientes/{cliente_id}/analises/{analise_id}")
def itens_analise(cliente_id: int, analise_id: int, u: dict = Depends(usuario_atual)):
    _cliente_ou_404(cliente_id, u)
    if analise_id not in {a["id"] for a in db.listar_analises(cliente_id)}:
        raise HTTPException(404, "Análise não encontrada.")
    return db.itens_das_analises([analise_id])


@app.delete("/api/clientes/{cliente_id}/analises/{analise_id}")
def excluir_analise(cliente_id: int, analise_id: int, u: dict = Depends(usuario_atual)):
    _cliente_ou_404(cliente_id, u)
    db.excluir_analise(analise_id, u["email"])
    return {"ok": True}


class Conexao(BaseModel):
    url_raiz: str = Field(min_length=4)
    usuario: str = Field(min_length=1)
    senha: str = ""  # vazio = usa a senha já salva
    filial: str = ""
    empresa: str = ""


@app.post("/api/clientes/{cliente_id}/conexao/testar")
def testar_conexao(cliente_id: int, dados: Conexao, u: dict = Depends(usuario_atual)):
    """Salva a conexão (senha criptografada) e faz uma consulta de teste na SA1."""
    senha = _salvar_conexao(cliente_id, dados, u, salvar_senha=False)
    hoje = date.today()
    try:
        r = consultar_tabela(dados.url_raiz, dados.usuario, senha, dados.filial, "SA1", hoje, hoje,
                             False, dados.empresa.strip())
    except ProtheusErro as e:
        return {"ok": False, "mensagem": str(e)}
    except Exception as e:
        return {"ok": False, "mensagem": f"Não foi possível conectar ao Protheus: {e}"}
    if dados.senha:  # só guarda a senha nova depois que ela funcionou
        db.atualizar_conexao(cliente_id, dados.url_raiz.strip(), dados.usuario.strip(), dados.filial.strip(),
                             dados.empresa.strip(), fechar(dados.senha))
    return {"ok": True, "mensagem": f"Conectado. A zStampAPI respondeu ({r['nome']})."}


class NovaAnalise(BaseModel):
    url_raiz: str = Field(min_length=4)
    usuario: str = Field(min_length=1)
    senha: str = ""  # vazio = usa a senha já salva
    filial: str = ""
    empresa: str = ""
    data_inicio: date
    data_fim: date
    modulos: list[str] = Field(min_length=1)
    descricao: str = ""
    criar_campos: bool = False


@app.post("/api/clientes/{cliente_id}/analises")
def nova_analise(cliente_id: int, dados: NovaAnalise, u: dict = Depends(usuario_atual)):
    _cliente_ou_404(cliente_id, u)
    if dados.data_inicio > dados.data_fim:
        raise HTTPException(400, "A data inicial não pode ser maior que a final.")
    invalidos = [m for m in dados.modulos if m not in MAPA_MODULOS]
    if invalidos:
        raise HTTPException(400, f"Módulos inválidos: {', '.join(invalidos)}")

    senha = _salvar_conexao(cliente_id, dados, u)
    tabelas = sorted({t for m in dados.modulos for t in MAPA_MODULOS[m]})
    resultados, sem_auditoria, criadas, erros = [], [], [], []
    for tabela in tabelas:
        try:
            r = consultar_tabela(dados.url_raiz, dados.usuario, senha, dados.filial, tabela,
                                 dados.data_inicio, dados.data_fim, dados.criar_campos, dados.empresa.strip())
        except EndpointNaoEncontrado as e:
            raise HTTPException(502, str(e))
        except ProtheusErro as e:
            if str(e).startswith("Acesso negado:"):
                raise HTTPException(502, str(e))
            erros.append({"tabela": tabela, "mensagem": str(e)})
            continue
        except Exception as e:
            raise HTTPException(502, f"Falha de rede ao consultar o Protheus: {e}")
        r.pop("bruto", None)
        if r["campos_criados"]:
            criadas.append(r)
        (resultados if r["auditoria"] else sem_auditoria).append(r)

    analise_id = None
    if resultados:
        analise_id = db.salvar_analise(cliente_id, dados.data_inicio, dados.data_fim, dados.filial.strip(),
                                       dados.modulos, resultados, u["email"], dados.descricao.strip())
    return {"analise_id": analise_id, "itens": resultados, "sem_auditoria": sem_auditoria,
            "criadas": criadas, "erros": erros}


@app.get("/api/clientes/{cliente_id}/comparacao")
def comparacao(cliente_id: int, ids: str, base: int | None = None, comparada: int | None = None,
               u: dict = Depends(usuario_atual)):
    _cliente_ou_404(cliente_id, u)
    validos = {a["id"] for a in db.listar_analises(cliente_id)}
    lista = [int(x) for x in ids.split(",") if x.strip().isdigit() and int(x) in validos]
    if len(lista) < 2:
        raise HTTPException(400, "Selecione pelo menos duas análises.")
    itens = db.itens_das_analises(lista)
    pv = matriz(itens)
    colunas = list(pv.columns)
    rot = {rotulo_analise(i): i["analise_id"] for i in itens}
    col_base = next((c for c in colunas if rot[c] == base), colunas[0])
    col_comp = next((c for c in colunas if rot[c] == comparada), colunas[-1])
    dif = diferenca(pv, col_base, col_comp)
    nan = lambda v: None if v != v else v  # noqa: E731  (NaN -> null)
    return {
        "analises": [{"id": rot[c], "rotulo": c} for c in colunas],
        "base": rot[col_base],
        "comparada": rot[col_comp],
        "total_base": int(pv[col_base].fillna(0).sum()),
        "total_comparada": int(pv[col_comp].fillna(0).sum()),
        "variacao": [{"tabela": r["Tabela"], "base": nan(r["Base"]), "comparada": nan(r["Comparada"]),
                      "variacao": nan(r["Variação"]), "variacao_pct": nan(r["Variação %"])}
                     for r in dif.to_dict("records")],
        "series": [{"tabela": t, "valores": [nan(v) for v in pv.loc[t].tolist()]} for t in pv.index],
    }


def _cliente_ou_404(cliente_id: int, u: dict) -> dict:
    c = db.obter_cliente(cliente_id, u["email"])
    if not c:
        raise HTTPException(404, "Cliente não encontrado.")
    return c


def _cliente_json(c: dict) -> dict:
    c = dict(c)
    senha_salva = bool(c.pop("senha_cripto", None))
    return {**c, "cnpj_formatado": cnpj_util.formatar(c["cnpj"]), "senha_salva": senha_salva}


def _salvar_conexao(cliente_id: int, dados, u: dict, salvar_senha: bool = True) -> str:
    """Grava a conexão e devolve a senha a usar: a digitada agora ou a que estava salva."""
    c = _cliente_ou_404(cliente_id, u)
    senha = dados.senha or abrir(c.get("senha_cripto"))
    if not senha:
        raise HTTPException(400, "Informe a senha do Protheus na aba Conexão.")
    db.atualizar_conexao(cliente_id, dados.url_raiz.strip(), dados.usuario.strip(), dados.filial.strip(),
                         dados.empresa.strip(), fechar(dados.senha) if dados.senha and salvar_senha else None)
    return senha


# ------------------------------------------------------------------ interface Angular
@app.get("/{caminho:path}", include_in_schema=False)
def spa(caminho: str):
    if caminho.startswith("api/"):
        raise HTTPException(404)
    arquivo = (settings.DIR_WEB / caminho).resolve()
    if caminho and arquivo.is_file() and settings.DIR_WEB.resolve() in arquivo.parents:
        return FileResponse(arquivo)
    indice = settings.DIR_WEB / "index.html"
    if not indice.exists():
        raise HTTPException(503, "Interface não compilada. Rode o instalar_vps.sh.")
    return FileResponse(indice)
