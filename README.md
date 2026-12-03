# Dashboard Controle de Uso

Painel web (Streamlit) que consulta a API `zStampAPI` do Protheus e mostra quantos registros foram
criados/alterados (`S_T_A_M_P_`) em cada tabela por módulo, num período.

## Funcionalidades

- **Login com Google** (autenticação nativa do Streamlit). No primeiro login a conta do usuário é criada com os dados do Google, e cada usuário vê só os próprios clientes e análises. Opcionalmente dá para restringir por e-mail/domínio.
- **Clientes por CNPJ:** informe o CNPJ, o nome fantasia é buscado na Receita (BrasilAPI, com CNPJ.ws como reserva)
  e você confirma o cadastro. Aceita também o CNPJ alfanumérico.
- **Análises por cliente:** cada execução fica salva com período, módulos e quantidades por tabela.
- **Comparação e evolução:** escolha análises anteriores, compare base × atual (variação absoluta e %) e veja
  o gráfico da evolução de cada tabela ao longo do tempo. Exporta CSV.

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `app.py` | Ponto de entrada: login e navegação |
| `dashboard/` | Telas, banco SQLite, consulta de CNPJ e cliente da API do Protheus |
| `zStamp.prw`, `zStampAPI.prw` | Fontes ADVPL (criação dos campos de stamp e a API REST) |
| `deploy/` | Instalação na VPS (systemd + Nginx) e guia [`deploy/DEPLOY.md`](deploy/DEPLOY.md) |
| `tests/` | Testes (`pytest`) |

## Rodar localmente (desenvolvimento)

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt pytest
DEV_LOGIN_EMAIL=voce@exemplo.com streamlit run app.py   # pula o login Google; NUNCA use na VPS
pytest -q
```

## Hospedar na VPS

Veja o passo a passo em [`deploy/DEPLOY.md`](deploy/DEPLOY.md).
