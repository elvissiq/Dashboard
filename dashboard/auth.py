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


_G_LOGO = (
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48'>"
    "<path fill='%23FFC107' d='M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z'/>"
    "<path fill='%23FF3D00' d='M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z'/>"
    "<path fill='%234CAF50' d='M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-7.9l-6.5 5C9.5 39.6 16.2 44 24 44z'/>"
    "<path fill='%231976D2' d='M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z'/>"
    "</svg>"
)

_CSS_LOGIN = """
<style>
  [data-testid="stAppViewContainer"] {
    background: radial-gradient(1200px 600px at 70% -10%, #2a2018 0%, #161412 55%, #121110 100%) !important;
  }
  [data-testid="stHeader"] { background: transparent !important; }
  [data-testid="stSidebar"], [data-testid="stToolbar"] { display: none; }
  .block-container { max-width: 500px !important; padding: 16vh 1rem 2rem !important; }
  .st-key-cartao_login {
    background: #1e1b19; border: 1px solid #2e2a27; border-radius: 22px;
    padding: 32px 32px 24px; gap: 14px !important; box-shadow: 0 20px 60px rgba(0,0,0,.45);
  }
  .login-marca { display: flex; align-items: center; gap: 12px; margin-bottom: 26px; }
  .login-marca .logo {
    width: 38px; height: 38px; border-radius: 10px; display: grid; place-items: center;
    background: #2a2622; border: 1px solid #3a3531; font-size: 20px;
  }
  .login-marca .nome { color: #f3eee9; font-weight: 700; font-size: 19px; letter-spacing: .2px; }
  .login-titulo { color: #f3eee9 !important; font-size: 30px !important; font-weight: 700 !important; margin: 0 0 6px !important; }
  .login-sub { color: #a39a92 !important; font-size: 15px !important; margin: 0 0 6px !important; line-height: 1.5; }
  .login-rodape { color: #7d756e !important; font-size: 12.5px !important; text-align: center; margin: 2px 0 0 !important; }
  .st-key-btn_google button {
    background: #f1ece6 url("__G__") no-repeat calc(50% - 80px) center / 18px 18px !important;
    color: #1b1917 !important; border: none !important; border-radius: 999px !important;
    height: 48px; font-weight: 600 !important; padding-left: 28px !important;
    transition: transform .08s ease, background-color .15s ease;
  }
  .st-key-btn_google button:hover { background-color: #ffffff !important; transform: translateY(-1px); }
  .st-key-btn_google button p { font-size: 15px !important; }
</style>
""".replace("__G__", _G_LOGO)


def _tela_login() -> None:
    st.markdown(_CSS_LOGIN, unsafe_allow_html=True)
    with st.container(key="cartao_login"):
        st.markdown(
            '<div class="login-marca"><div class="logo">📊</div><div class="nome">Dashboard Controle de Uso</div></div>'
            '<p class="login-titulo">Entrar</p>'
            '<p class="login-sub">Acompanhe a evolução dos cadastros da base Protheus dos seus clientes.</p>',
            unsafe_allow_html=True,
        )
        st.button("Entrar com Google", key="btn_google", use_container_width=True,
                  on_click=st.login, args=("google",))
        st.markdown('<p class="login-rodape">No primeiro acesso sua conta é criada automaticamente.</p>',
                    unsafe_allow_html=True)


def sair() -> None:
    if DEV_LOGIN_EMAIL:
        return
    st.logout()
