# Dashboard Controle de Uso

Painel web (telas em Angular + PO UI, API em Python/FastAPI) que consulta a API `zStampAPI` do Protheus e mostra quantos registros foram
criados/alterados (`S_T_A_M_P_`) em cada tabela por módulo, num período.

## Funcionalidades

- **Login com Google** (OAuth do Google feito pela API). No primeiro login a conta do usuário é criada com os dados do Google, e cada usuário vê só os próprios clientes e análises. Opcionalmente dá para restringir por e-mail/domínio.
- **Clientes por CNPJ:** informe o CNPJ, o nome fantasia é buscado na Receita (BrasilAPI, com CNPJ.ws como reserva)
  e você confirma o cadastro. Aceita também o CNPJ alfanumérico.
- **Análises por cliente:** cada execução fica salva com período, módulos e quantidades por tabela.
- **Comparação e evolução:** escolha análises anteriores, compare base × atual (variação absoluta e %) e veja
  o gráfico da evolução de cada tabela ao longo do tempo. Exporta CSV.
- **Tema** do sistema, claro ou escuro, salvo por usuário.
- **Tabelas sem campos de auditoria** são avisadas, e dá para pedir que o `zStampAPI` crie os campos.

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `api/` | API FastAPI: login Google, clientes, análises, comparação; também entrega as telas |
| `web/` | Telas em Angular + PO UI (`web/dist` já vem compilado) |
| `dashboard/` | Banco SQLite, consulta de CNPJ e cliente da API do Protheus |
| `zStamp.prw`, `zStampAPI.prw` | Fontes ADVPL (criação dos campos de stamp e a API REST) |
| `deploy/` | Instalação na VPS (systemd + Nginx) e guia [`deploy/DEPLOY.md`](deploy/DEPLOY.md) |
| `tests/` | Testes (`pytest`) |

## Rodar localmente (desenvolvimento)

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt pytest
DEV_LOGIN_EMAIL=voce@exemplo.com uvicorn api.main:app --port 8501   # pula o login Google; NUNCA use na VPS
pytest -q

# telas (Node 22): recompila em web/dist
cd web && npm ci && npx ng build
```

## Hospedar na VPS

Veja o passo a passo em [`deploy/DEPLOY.md`](deploy/DEPLOY.md).
