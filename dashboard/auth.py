"""Login com Google via autenticação nativa do Streamlit (st.login / st.user)."""
import os

import streamlit as st

from .config import email_autorizado

# Somente para testes locais sem Google. NUNCA defina isso na VPS.
DEV_LOGIN_EMAIL = os.environ.get("DEV_LOGIN_EMAIL", "").strip()


def _auth_configurado() -> bool:
    try:
        return "auth" in st.secrets
    except Exception:
        return False


def usuario_logado() -> dict:
    """Garante que há um usuário autorizado. Se não houver, desenha a tela de login e interrompe."""
    if DEV_LOGIN_EMAIL:
        st.sidebar.warning("Modo de desenvolvimento: login Google desativado.")
        return {"email": DEV_LOGIN_EMAIL, "name": DEV_LOGIN_EMAIL.split("@")[0], "picture": None}

    if not _auth_configurado():
        st.error("O login Google ainda não foi configurado. Veja o passo a passo em deploy/DEPLOY.md.")
        st.stop()

    if not st.user.is_logged_in:
        _tela_login()
        st.stop()

    email = st.user.get("email")
    if not email_autorizado(email) or st.user.get("email_verified") is False:
        st.title("🔒 Acesso não autorizado")
        st.write(f"A conta **{email}** não tem permissão para usar este Dashboard.")
        st.write("Peça ao administrador para incluir seu e-mail em `ALLOWED_EMAILS` ou seu domínio em `ALLOWED_DOMAINS`.")
        st.button("Sair e entrar com outra conta", on_click=st.logout)
        st.stop()

    return {"email": email, "name": st.user.get("name") or email, "picture": st.user.get("picture")}


def _tela_login() -> None:
    _, centro, _ = st.columns([1, 1.2, 1])
    with centro:
        st.markdown("<div style='height: 12vh'></div>", unsafe_allow_html=True)
        st.markdown("## 📊 Dashboard Controle de Uso")
        st.write("Acompanhe a evolução dos cadastros da base Protheus dos seus clientes.")
        st.button("Entrar com Google", type="primary", use_container_width=True,
                  on_click=st.login, args=("google",))
        st.caption("Use sua conta Google autorizada.")


def sair() -> None:
    if DEV_LOGIN_EMAIL:
        return
    st.logout()
