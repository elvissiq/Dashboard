"""Telas do Dashboard: clientes, cadastro, análises e comparação."""
import html
from datetime import date, datetime, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from . import cnpj as cnpj_util
from . import db
from .estilo import cabecalho
from .comparacao import diferenca, matriz, rotulo_analise
from .config import MAPA_MODULOS
from .protheus import EndpointNaoEncontrado, ProtheusErro, consultar_tabela


def _br(n) -> str:
    return f"{int(n):,}".replace(",", ".")


def _data_br(iso: str | None) -> str:
    if not iso:
        return "—"
    try:
        return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return date.fromisoformat(iso).strftime("%d/%m/%Y")


def abrir_cliente(cliente_id: int | None) -> None:
    if cliente_id is None:
        st.query_params.clear()
    else:
        st.query_params["cliente"] = str(cliente_id)


# ===================================================================== início
def tela_inicial(usuario: dict) -> None:
    cabecalho("Clientes", "Cadastre seus clientes pelo CNPJ e acompanhe a evolução da base.", ["Início", "Clientes"])

    with st.expander("Cadastrar novo cliente", icon=":material/add_business:", expanded=not db.listar_clientes(usuario["email"])):
        _form_cadastro(usuario)

    busca = st.text_input("Buscar cliente", placeholder="Nome fantasia, razão social ou CNPJ",
                          label_visibility="collapsed", icon=":material/search:")
    clientes = db.listar_clientes(usuario["email"], cnpj_util.limpar(busca) if busca and cnpj_util.limpar(busca).isdigit() else busca)

    if not clientes:
        st.info("Nenhum cliente encontrado. Cadastre o primeiro pelo CNPJ acima.")
        return

    for c in clientes:
        with st.container(border=True):
            col1, col2, col3 = st.columns([4, 2, 1], vertical_alignment="center")
            with col1:
                meta = " · ".join(x for x in (cnpj_util.formatar(c["cnpj"]), c["razao_social"]) if x)
                st.markdown(f'<div class="cliente-nome">{html.escape(c["nome_fantasia"])}</div>'
                            f'<div class="cliente-meta">{html.escape(meta)}</div>', unsafe_allow_html=True)
            with col2:
                st.markdown(f'<span class="selo">{c["total_analises"]} análise(s)</span>'
                            f'<div class="cliente-meta" style="margin-top:4px">Última: {_data_br(c["ultima_analise"])}</div>',
                            unsafe_allow_html=True)
            with col3:
                st.button("Abrir", key=f"abrir_{c['id']}", use_container_width=True, type="primary",
                          on_click=abrir_cliente, args=(c["id"],))


def _form_cadastro(usuario: dict) -> None:
    ss = st.session_state
    with st.form("form_cnpj", border=False):
        col1, col2 = st.columns([3, 1], vertical_alignment="bottom")
        with col1:
            cnpj_digitado = st.text_input("CNPJ do cliente", placeholder="00.000.000/0000-00")
        with col2:
            consultar = st.form_submit_button("🔎 Consultar na Receita", use_container_width=True)

    if consultar:
        ss.pop("cnpj_consulta", None)
        c = cnpj_util.limpar(cnpj_digitado)
        if not cnpj_util.validar(c):
            st.error("CNPJ inválido. Confira os dígitos.")
        elif (existente := db.obter_cliente_por_cnpj(c, usuario["email"])):
            st.warning(f"Este CNPJ já está cadastrado como **{existente['nome_fantasia']}**.")
            st.button("Abrir cliente", on_click=abrir_cliente, args=(existente["id"],))
        else:
            with st.spinner("Consultando a Receita Federal..."):
                try:
                    ss.cnpj_consulta = cnpj_util.consultar(c)
                except cnpj_util.ConsultaCNPJErro as e:
                    st.error(str(e))
                    ss.cnpj_consulta = {"cnpj": c, "razao_social": "", "nome_fantasia": "",
                                        "situacao": "", "municipio": "", "uf": "", "manual": True}

    dados = ss.get("cnpj_consulta")
    if not dados:
        return

    st.markdown("##### Confirme os dados do cliente")
    if dados.get("manual"):
        st.caption("A consulta não retornou dados. Você pode preencher o nome manualmente.")
    else:
        info = [f"**Razão social:** {dados['razao_social']}"]
        if dados.get("situacao"):
            info.append(f"**Situação:** {dados['situacao']}")
        if dados.get("municipio"):
            info.append(f"**Município:** {dados['municipio']}/{dados['uf']}")
        st.markdown("  \n".join(info))
        if not dados.get("nome_fantasia"):
            st.caption("A Receita não tem nome fantasia para este CNPJ. Sugerimos a razão social; ajuste se quiser.")

    with st.form("form_confirmar", border=False):
        nome = st.text_input("Nome fantasia", value=dados.get("nome_fantasia") or dados.get("razao_social") or "")
        col1, col2 = st.columns(2)
        confirmar = col1.form_submit_button("✅ Confirmar cadastro", type="primary", use_container_width=True)
        cancelar = col2.form_submit_button("Cancelar", use_container_width=True)

    if cancelar:
        ss.pop("cnpj_consulta", None)
        st.rerun()
    if confirmar:
        if not nome.strip():
            st.error("Informe o nome fantasia.")
            return
        novo_id = db.criar_cliente(dados["cnpj"], nome.strip(), dados.get("razao_social") or "",
                                   usuario["email"], dados.get("municipio") or "", dados.get("uf") or "")
        ss.pop("cnpj_consulta", None)
        abrir_cliente(novo_id)
        st.rerun()


# ===================================================================== cliente
def tela_cliente(cliente_id: int, usuario: dict) -> None:
    cliente = db.obter_cliente(cliente_id, usuario["email"])
    if not cliente:
        st.error("Cliente não encontrado.")
        st.button("← Voltar para clientes", on_click=abrir_cliente, args=(None,))
        return

    partes = [f"CNPJ {cnpj_util.formatar(cliente['cnpj'])}", cliente.get("razao_social")]
    if cliente.get("municipio"):
        partes.append(f"{cliente['municipio']}/{cliente['uf']}")
    cabecalho(cliente["nome_fantasia"], " · ".join(p for p in partes if p), ["Início", "Clientes", cliente["nome_fantasia"]])

    analises = db.listar_analises(cliente_id)
    aba_hist, aba_evol, aba_nova = st.tabs([":material/history: Análises realizadas", ":material/monitoring: Comparar e evolução", ":material/add_chart: Nova análise"])
    with aba_hist:
        _historico(analises, usuario)
    with aba_evol:
        _evolucao(analises)
    with aba_nova:
        _nova_analise(cliente, usuario)


def _historico(analises: list[dict], usuario: dict) -> None:
    if not analises:
        st.info("Nenhuma análise para este cliente ainda. Use a aba **Nova análise**.")
        return

    tabela = pd.DataFrame([{
        "Nº": a["id"],
        "Realizada em": _data_br(a["criado_em"]),
        "Período": f"{_data_br(a['data_inicio'])} a {_data_br(a['data_fim'])}",
        "Módulos": ", ".join(a["modulos"]),
        "Registros": int(a["total_registros"]),
        "Descrição": a["descricao"] or "",
        "Por": a["criado_por"],
    } for a in analises])
    st.caption("Selecione uma análise para ver o detalhe.")
    evento = st.dataframe(tabela, hide_index=True, use_container_width=True,
                          on_select="rerun", selection_mode="single-row", key="sel_hist")
    linhas = evento.selection.rows if evento else []
    if not linhas:
        return

    a = analises[linhas[0]]
    itens = db.itens_das_analises([a["id"]])
    _mostrar_resultado([{"tabela": i["tabela"], "nome": i["nome"], "quantidade": i["quantidade"],
                         "inclusoes": i.get("inclusoes")} for i in itens],
                       chave=f"det_{a['id']}")
    with st.popover("🗑️ Excluir esta análise"):
        st.write("Esta ação não pode ser desfeita.")
        if st.button("Confirmar exclusão", type="primary", key=f"del_{a['id']}"):
            db.excluir_analise(a["id"], usuario["email"])
            st.rerun()


def _evolucao(analises: list[dict]) -> None:
    if len(analises) < 2:
        st.info("Faça pelo menos duas análises deste cliente para comparar a evolução dos cadastros.")
        return

    cronologicas = list(reversed(analises))
    rotulos = {a["id"]: rotulo_analise(a) for a in cronologicas}
    escolhidas = st.multiselect(
        "Análises a comparar", options=[a["id"] for a in cronologicas],
        default=[a["id"] for a in cronologicas[-6:]], format_func=lambda i: rotulos[i],
        placeholder="Selecione as análises",
    )
    if len(escolhidas) < 2:
        st.warning("Selecione pelo menos duas análises.")
        return

    pv = matriz(db.itens_das_analises(escolhidas))
    colunas = list(pv.columns)

    col1, col2 = st.columns(2)
    base = col1.selectbox("Análise base", colunas, index=0)
    comparada = col2.selectbox("Comparar com", colunas, index=len(colunas) - 1)

    total_base, total_comp = pv[base].sum(), pv[comparada].sum()
    m1, m2, m3 = st.columns(3)
    m1.metric("Registros na base", _br(total_base))
    m2.metric("Registros na comparada", _br(total_comp), delta=_br(total_comp - total_base) if total_comp != total_base else None)
    if total_base:
        m3.metric("Variação total", f"{(total_comp - total_base) / total_base * 100:+.1f}%".replace(".", ","))

    dif = diferenca(pv, base, comparada)
    st.write("#### Variação por tabela")
    st.dataframe(
        dif, hide_index=True, use_container_width=True,
        column_config={
            "Base": st.column_config.NumberColumn(format="localized"),
            "Comparada": st.column_config.NumberColumn(format="localized"),
            "Variação": st.column_config.NumberColumn(format="%+d"),
            "Variação %": st.column_config.NumberColumn(format="%+.1f%%"),
        },
    )

    st.write("#### Evolução ao longo das análises")
    longo = pv.reset_index().melt(id_vars="Tabela", var_name="Análise", value_name="Quantidade")
    longo["Análise"] = pd.Categorical(longo["Análise"], categories=colunas, ordered=True)
    longo = longo.sort_values("Análise")
    fig = px.line(longo, x="Análise", y="Quantidade", color="Tabela", markers=True)
    fig.update_layout(xaxis_title=None, legend_title=None, height=460)
    st.plotly_chart(fig, use_container_width=True)

    with st.expander("Ver todas as análises lado a lado"):
        st.dataframe(pv, use_container_width=True)
        st.download_button("📥 Baixar comparação (CSV)", pv.to_csv().encode("utf-8-sig"),
                           "comparacao_analises.csv", "text/csv")


def _nova_analise(cliente: dict, usuario: dict) -> None:
    ultima = st.session_state.get("ultima_analise")
    if ultima and ultima["cliente_id"] == cliente["id"]:
        st.success(f"Análise nº {ultima['id']} salva. Ela já aparece no histórico e na comparação.")
        _avisar_sem_auditoria(ultima.get("sem_auditoria", []), ultima.get("criadas", []))
        _mostrar_resultado(ultima["itens"], chave=f"nova_{ultima['id']}")
        if st.button("Fazer outra análise"):
            st.session_state.pop("ultima_analise", None)
            st.rerun()
        return

    with st.form("form_analise"):
        st.write("##### Acesso ao Protheus do cliente")
        url_raiz = st.text_input("URL raiz do servidor REST", value=cliente.get("url_raiz") or "",
                                 placeholder="https://IP:Porta/rest")
        c1, c2, c3 = st.columns(3)
        usuario_api = c1.text_input("Usuário", value=cliente.get("usuario_api") or "")
        senha = c2.text_input("Senha", type="password", help="A senha não é salva.")
        filial = c3.text_input("Filial", value=cliente.get("filial") or "", placeholder="Ex: 010101")

        st.write("##### Período e módulos")
        c1, c2 = st.columns(2)
        data_inicio = c1.date_input("De", datetime.now() - timedelta(days=30), format="DD/MM/YYYY")
        data_fim = c2.date_input("Até", datetime.now() + timedelta(days=1), format="DD/MM/YYYY")
        modulos = st.multiselect("Módulos", list(MAPA_MODULOS.keys()), placeholder="Selecione os módulos")
        descricao = st.text_input("Descrição (opcional)", placeholder="Ex: Antes do treinamento de compras")
        criar_campos = st.checkbox(
            "Criar os campos de auditoria nas tabelas que não tiverem",
            help="Cria S_T_A_M_P_ e I_N_S_D_T na tabela do banco do cliente. Precisa de acesso exclusivo à tabela "
                 "(ninguém usando), então prefira fora do horário de uso. A contagem começa a partir da criação.",
        )
        debug = st.checkbox("Modo debug (ver JSON da API)")
        gerar = st.form_submit_button("🚀 Gerar e salvar análise", type="primary", use_container_width=True)

    if not gerar:
        return
    if not url_raiz or not usuario_api or not senha or not modulos:
        st.error("Preencha URL, usuário, senha e selecione ao menos um módulo.")
        return
    if data_inicio > data_fim:
        st.error("A data 'De' não pode ser maior que 'Até'.")
        return

    tabelas = sorted({t for m in modulos for t in MAPA_MODULOS[m]})
    resultados, sem_auditoria, criadas, erro = [], [], [], None
    barra = st.progress(0.0)
    for i, tabela in enumerate(tabelas):
        barra.progress((i + 1) / len(tabelas), text=f"Consultando {tabela}...")
        try:
            r = consultar_tabela(url_raiz, usuario_api, senha, filial, tabela, data_inicio, data_fim, criar_campos)
            if debug:
                st.write(f"Debug {tabela}:", r["bruto"])
            if r["campos_criados"]:
                criadas.append(r)
            if r["auditoria"]:
                resultados.append(r)
            else:
                sem_auditoria.append(r)
        except EndpointNaoEncontrado as e:
            st.error(str(e))
            erro = e
            break
        except ProtheusErro as e:
            st.error(str(e))
            if "Acesso negado" in str(e):
                erro = e
                break
        except Exception as e:
            erro = e
            st.error(f"Falha de rede ao consultar o Protheus: {e}")
            break
    barra.empty()

    db.atualizar_conexao(cliente["id"], url_raiz.strip(), usuario_api.strip(), filial.strip())
    if erro:
        st.warning("A análise não foi salva porque a consulta não terminou.")
        return
    if not resultados:
        _avisar_sem_auditoria(sem_auditoria, criadas)
        st.warning("A análise não foi salva porque nenhuma tabela tem os campos de auditoria.")
        return

    analise_id = db.salvar_analise(cliente["id"], data_inicio, data_fim, filial.strip(), modulos,
                                   resultados, usuario["email"], descricao.strip())
    # Recarrega a tela para o histórico e a comparação já incluírem a nova análise
    st.session_state.ultima_analise = {"id": analise_id, "cliente_id": cliente["id"], "itens": resultados,
                                       "sem_auditoria": sem_auditoria, "criadas": criadas}
    st.rerun()


def _avisar_sem_auditoria(sem_auditoria: list[dict], criadas: list[dict]) -> None:
    if criadas:
        st.info("Campos de auditoria criados agora em: " + ", ".join(f"{c['nome']} ({c['tabela']})" for c in criadas)
                + ". Essas tabelas começam a ser contabilizadas a partir das próximas inclusões e alterações.")
    if not sem_auditoria:
        return
    with st.expander(f"⚠️ {len(sem_auditoria)} tabela(s) sem campos de auditoria, fora da contagem", expanded=True):
        st.dataframe(
            pd.DataFrame([{"Tabela": t["nome"], "Código": t["tabela"], "Motivo": t["mensagem"]} for t in sem_auditoria]),
            hide_index=True, use_container_width=True,
        )
        st.caption("Para incluí-las, gere a análise de novo marcando **Criar os campos de auditoria nas tabelas que "
                   "não tiverem**, de preferência fora do horário de uso do cliente.")


def _mostrar_resultado(itens: list[dict], chave: str) -> None:
    if not itens:
        st.info("Sem dados.")
        return
    linhas = []
    for i in itens:
        linha = {"Tabela": i["nome"], "Código": i["tabela"], "Quantidade": int(i["quantidade"])}
        if i.get("inclusoes") is not None:
            linha["Inclusões"] = int(i["inclusoes"])
        linhas.append(linha)
    df = pd.DataFrame(linhas)
    df = df.sort_values("Quantidade", ascending=False)
    st.metric("Total de registros no período", _br(df["Quantidade"].sum()))
    c1, c2 = st.columns([2, 1])
    with c1:
        fig = px.bar(df, x="Tabela", y="Quantidade", color="Tabela", text_auto=True)
        fig.update_layout(showlegend=False, xaxis_title=None)
        st.plotly_chart(fig, use_container_width=True, key=f"graf_{chave}")
    with c2:
        st.dataframe(df, hide_index=True, use_container_width=True)
    st.download_button("📥 Baixar CSV", df.to_csv(index=False).encode("utf-8-sig"),
                       f"analise_{chave}.csv", "text/csv", key=f"csv_{chave}")
