"""Visual do app: tema claro com barra superior escura, menu lateral e cartões brancos."""
import html

import streamlit as st

AZUL_ESCURO = "#0B2135"
AZUL = "#0C9ABE"

_PALETAS = {
    "light": {"card": "#FFFFFF", "borda": "#DDE2E8", "titulo": "#101828", "texto": "#344054",
              "texto2": "#667085", "hover": "#EAF6FA", "ativo": "#0A7D9B", "sombra": "rgba(16,24,40,.06)"},
    "dark": {"card": "#18222D", "borda": "#2A3746", "titulo": "#F2F5F8", "texto": "#C9D3DD",
             "texto2": "#8B9AAB", "hover": "#16384A", "ativo": "#5CC8E4", "sombra": "rgba(0,0,0,.35)"},
}

_CSS = """
<style>
  :root { __VARS__ }
  /* Barra superior fixa */
  [data-testid="stHeader"] { background: transparent; height: 0; }
  [data-testid="stToolbar"] { display: none; }
  .topo {
    position: fixed; top: 0; left: 0; right: 0; height: 56px; z-index: 999990;
    background: __AZUL_ESCURO__; border-bottom: 3px solid __AZUL__;
    display: flex; align-items: center; justify-content: space-between; padding: 0 22px;
    font-family: "Source Sans Pro", sans-serif;
  }
  .topo .marca { display: flex; align-items: center; gap: 12px; color: #fff; }
  .topo .marca .logo {
    width: 30px; height: 30px; border-radius: 8px; background: __AZUL__;
    display: grid; place-items: center; font-size: 16px;
  }
  .topo .marca .nome { font-weight: 700; font-size: 17px; letter-spacing: .2px; }
  .topo .marca .sep { width: 1px; height: 22px; background: rgba(255,255,255,.25); }
  .topo .marca .modulo { font-weight: 600; font-size: 15px; color: #cfe3ee; }
  .topo .usuario { display: flex; align-items: center; gap: 10px; color: #dfe8ef; font-size: 14px; }
  .topo .usuario img, .topo .usuario .inicial {
    width: 32px; height: 32px; border-radius: 50%; border: 2px solid rgba(255,255,255,.6); object-fit: cover;
  }
  .topo .usuario .inicial { display: grid; place-items: center; background: __AZUL__; color: #fff; font-weight: 700; }

  /* Espaço para a barra */
  .block-container { padding-top: 84px !important; max-width: 1280px; }
  [data-testid="stSidebar"] { top: 56px !important; height: calc(100vh - 56px) !important; }
  [data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"] { top: 66px !important; }
  [data-testid="stSidebarHeader"] { display: none; }
  [data-testid="stSidebarUserContent"] { padding-top: 16px; }

  /* Menu lateral */
  [data-testid="stSidebar"] .stButton button {
    justify-content: flex-start; border: 0; background: transparent; color: var(--texto);
    font-weight: 600; padding: 10px 14px; border-radius: 6px;
  }
  [data-testid="stSidebar"] .stButton button > div { justify-content: flex-start; width: 100%; }
  [data-testid="stSidebar"] [data-testid="stButtonGroup"] button { padding: 4px 6px; min-height: 34px; }
  [data-testid="stSidebar"] [data-testid="stButtonGroup"] button p { font-size: 13px; }
  [data-testid="stSidebar"] .stButton button:hover { background: var(--hover); color: var(--ativo); }
  [data-testid="stSidebar"] .st-key-menu_ativo button {
    background: var(--hover); color: var(--ativo); box-shadow: inset 3px 0 0 __AZUL__;
  }
  .menu-titulo { font-size: 11px; font-weight: 700; color: var(--texto2); letter-spacing: .08em;
                 text-transform: uppercase; margin: 6px 6px 4px; }

  /* Cabeçalho de página */
  .trilha { color: var(--texto2) !important; font-size: 13px !important; margin-bottom: 2px; }
  .trilha b { color: __AZUL__; font-weight: 600; }
  .titulo-pagina { font-size: 28px !important; font-weight: 700 !important; color: var(--titulo); margin: 0; line-height: 1.25; }
  .sub-pagina { color: var(--texto2) !important; font-size: 14px !important; margin: 4px 0 8px; }

  /* Cartões */
  [data-testid="stVerticalBlockBorderWrapper"], [data-testid="stExpander"] details,
  .stTabs [data-baseweb="tab-panel"] {
    background: var(--card);
  }
  [data-testid="stVerticalBlockBorderWrapper"] { box-shadow: 0 1px 2px var(--sombra); }
  [data-testid="stExpander"] details { box-shadow: 0 1px 2px var(--sombra); }
  .stTabs [data-baseweb="tab-list"] { gap: 4px; border-bottom: 1px solid var(--borda); }
  .stTabs [data-baseweb="tab"] { padding: 10px 16px; font-weight: 600; }
  .stTabs [data-baseweb="tab-panel"] {
    border: 1px solid var(--borda); border-top: 0; border-radius: 0 0 8px 8px; padding: 20px !important;
  }
  [data-testid="stMetric"] {
    background: var(--card); border: 1px solid var(--borda); border-radius: 8px; padding: 14px 16px;
  }
  .cliente-nome { font-weight: 700; font-size: 16px; color: var(--titulo); }
  .cliente-meta { color: var(--texto2); font-size: 13px; }
  .selo { display: inline-block; background: var(--hover); color: var(--ativo); border-radius: 999px;
          padding: 2px 10px; font-size: 12px; font-weight: 600; }
</style>
""".replace("__AZUL_ESCURO__", AZUL_ESCURO).replace("__AZUL__", AZUL)


def tema_atual() -> str:
    try:
        return "dark" if st.context.theme.type == "dark" else "light"
    except Exception:
        return "light"


def aplicar(usuario: dict, modulo: str = "Controle de Uso") -> None:
    pal = _PALETAS[tema_atual()]
    st.markdown(_CSS.replace("__VARS__", " ".join(f"--{k}: {v};" for k, v in pal.items())),
                unsafe_allow_html=True)
    nome = html.escape(usuario.get("name") or usuario["email"])
    if usuario.get("picture"):
        avatar = f'<img src="{html.escape(usuario["picture"])}" referrerpolicy="no-referrer" alt="">'
    else:
        avatar = f'<div class="inicial">{nome[:1].upper()}</div>'
    st.markdown(
        f'<div class="topo"><div class="marca"><div class="logo">📊</div><span class="nome">Dashboard</span>'
        f'<span class="sep"></span><span class="modulo">{html.escape(modulo)}</span></div>'
        f'<div class="usuario"><span>{nome}</span>{avatar}</div></div>',
        unsafe_allow_html=True,
    )


def cabecalho(titulo: str, subtitulo: str = "", trilha: list[str] | None = None) -> None:
    partes = []
    if trilha:
        itens = [html.escape(t) for t in trilha]
        itens[-1] = f"<b>{itens[-1]}</b>"
        partes.append(f'<div class="trilha">{" / ".join(itens)}</div>')
    partes.append(f'<p class="titulo-pagina">{html.escape(titulo)}</p>')
    if subtitulo:
        partes.append(f'<p class="sub-pagina">{html.escape(subtitulo)}</p>')
    st.markdown("".join(partes), unsafe_allow_html=True)


# ------------------------------------------------------------------ tema
TEMAS = {"Sistema": "System", "Claro": "Light", "Escuro": "Dark"}


def sincronizar_tema(preferencia: str) -> None:
    """Grava a preferência no navegador (o Streamlit lê o tema do localStorage) e recarrega se mudou."""
    import json

    import streamlit.components.v1 as components

    valor = TEMAS.get(preferencia, "System")
    components.html(
        f"""<script>
        try {{
          const p = window.parent;
          const chave = "stActiveTheme-" + p.location.pathname + "-v2";
          const atual = p.localStorage.getItem(chave);
          const quero = {json.dumps(json.dumps(valor))};
          const igual = atual === quero || (atual === null && quero === '"System"');
          if (!igual) {{ p.localStorage.setItem(chave, quero); p.location.reload(); }}
        }} catch (e) {{}}
        </script>""",
        height=0,
    )
