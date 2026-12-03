import streamlit as st

from dashboard import db
from dashboard.auth import sair, usuario_logado
from dashboard.views import abrir_cliente, tela_cliente, tela_inicial

st.set_page_config(page_title="Dashboard Controle de Uso", page_icon="📊", layout="wide")

db.inicializar()
usuario = usuario_logado()

with st.sidebar:
    if usuario.get("picture"):
        st.image(usuario["picture"], width=48)
    st.markdown(f"**{usuario['name']}**  \n{usuario['email']}")
    st.button("🏢 Clientes", use_container_width=True, on_click=abrir_cliente, args=(None,))
    st.button("Sair", use_container_width=True, on_click=sair)

cliente_param = st.query_params.get("cliente")
if cliente_param and cliente_param.isdigit():
    tela_cliente(int(cliente_param), usuario)
else:
    tela_inicial(usuario)
