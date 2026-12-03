import streamlit as st

from dashboard import db, estilo
from dashboard.auth import sair, usuario_logado
from dashboard.views import abrir_cliente, tela_cliente, tela_inicial

st.set_page_config(page_title="Dashboard Controle de Uso", page_icon="📊", layout="wide")

db.inicializar()
usuario = usuario_logado()
if st.session_state.get("usuario_registrado") != usuario["email"]:
    # Primeiro login cria a conta com os dados do Google; os seguintes atualizam nome, foto e último acesso
    if db.registrar_acesso(usuario["email"], usuario["name"], usuario.get("picture")):
        st.toast(f"Bem-vindo, {usuario['name']}! Sua conta foi criada.")
    st.session_state.usuario_registrado = usuario["email"]

estilo.aplicar(usuario)
cliente_param = st.query_params.get("cliente")
cliente_aberto = int(cliente_param) if cliente_param and cliente_param.isdigit() else None

with st.sidebar:
    st.markdown('<div class="menu-titulo">Menu</div>', unsafe_allow_html=True)
    st.button("Clientes", icon=":material/apartment:", use_container_width=True,
              key="menu_ativo" if cliente_aberto is None else "menu_clientes",
              on_click=abrir_cliente, args=(None,))
    if cliente_aberto is not None and (c := db.obter_cliente(cliente_aberto, usuario["email"])):
        st.button(c["nome_fantasia"], icon=":material/analytics:", use_container_width=True, key="menu_ativo")
    st.markdown('<div class="menu-titulo" style="margin-top:18px">Aparência</div>', unsafe_allow_html=True)
    tema = db.obter_tema(usuario["email"])
    novo_tema = st.segmented_control("Tema", list(estilo.TEMAS), default=tema, key="tema_sel",
                                     label_visibility="collapsed", width="stretch",
                                     format_func=lambda t: {"Sistema": ":material/contrast:", "Claro": ":material/light_mode:",
                                                            "Escuro": ":material/dark_mode:"}[t] + " " + t)
    if novo_tema and novo_tema != tema:
        db.salvar_tema(usuario["email"], novo_tema)
        tema = novo_tema
    estilo.sincronizar_tema(tema)
    st.markdown('<div class="menu-titulo" style="margin-top:18px">Conta</div>', unsafe_allow_html=True)
    st.button("Sair", icon=":material/logout:", use_container_width=True, on_click=sair)

if cliente_aberto is not None:
    tela_cliente(cliente_aberto, usuario)
else:
    tela_inicial(usuario)
