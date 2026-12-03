# Dashboard Controle de Uso

O **Controle de Uso** mostra o quanto cada cliente usa o Protheus. Ele conta, em cada tabela dos módulos escolhidos,
quantos registros foram **incluídos ou alterados num período**. Para isso usa os campos de auditoria do banco
(`S_T_A_M_P_` e `I_N_S_D_T`). Cada análise fica guardada, e você compara uma com a outra para ver a base do cliente
crescer (ou parar) ao longo do tempo.

Acesse em <https://dashboard.protheus-vpsoracle.duckdns.org> e entre com a sua conta Google.

## Como usar

1. **Entre com o Google.** No primeiro acesso a sua conta é criada automaticamente. Cada usuário vê só os próprios clientes.
2. **Cadastre o cliente pelo CNPJ.** Em *Clientes → Novo cliente*, informe o CNPJ e clique em *Consultar*. Os dados vêm da
   Receita, e você confirma ou ajusta o nome fantasia antes de salvar.
3. **Rode uma análise.** No cliente, abra a aba *Nova análise* e preencha:
   - **URL do REST** do Protheus do cliente, normalmente terminando em `/rest` (ex.: `https://servidor:8181/rest`);
   - **usuário e senha** de um usuário do Protheus com acesso ao REST;
   - **filial** (opcional), **período** e **módulos**.

   Clique em *Executar análise*. O resultado mostra os registros por tabela e fica salvo.
4. **Compare.** Na aba *Comparar e evolução*, escolha as análises. Você vê o total de cada uma, a variação entre duas
   delas (absoluta e em %) e os gráficos de evolução, e pode exportar para CSV.

> A consulta sai do servidor do Dashboard, não do seu computador. O REST do Protheus do cliente precisa estar
> acessível pela internet. Endereços que só funcionam pela VPN ou pela rede interna do cliente não respondem.

## Pré-requisito no Protheus do cliente: aplicar o patch `zStampAPI.ptm`

O Dashboard conversa com o Protheus por uma API própria, a **`zStampAPI`**. Ela **não existe no Protheus padrão**, então
antes da primeira análise é preciso **aplicar o patch [`zStampAPI.ptm`](zStampAPI.ptm) no repositório (RPO) do cliente**.
Sem ele, a análise para com o aviso de que a API não foi encontrada (HTTP 404).

O patch contém o fonte [`zStampAPI.prw`](zStampAPI.prw), a API REST `GET /api/retail/v1/zStampAPI`. Ela conta os
registros de uma tabela no período e, quando pedido, cria os campos de auditoria que faltam.

### Passo a passo

1. **Aplique o patch** com o TOTVS Developer Studio (VS Code com a extensão *TOTVS Developer Studio*): conecte no
   AppServer do cliente, abra o menu de patches (*Aplicar patch*), escolha o arquivo `zStampAPI.ptm` e confirme.
   Faça isso em **todos os ambientes** que o Dashboard vai consultar. Se o AppServer usar RPO por ambiente ou
   balanceamento, aplique em cada um ou siga a rotina de troca de RPO do cliente.
2. **Confirme que o REST está ativo** no AppServer (seção de REST/HTTP no `appserver.ini`) e anote a URL base,
   normalmente `https://servidor:porta/rest`.
3. **Teste a API** no navegador ou com `curl`, usando um usuário do Protheus:
   ```bash
   curl -u usuario:senha "https://servidor:porta/rest/api/retail/v1/zStampAPI?table=SA1&data_inicio=01/11/2026&data_fim=30/11/2026"
   ```
   O retorno esperado é um JSON com `tabela`, `nome`, `quantidade`, `inclusoes` e `auditoria`.
4. **Use essa mesma URL base** (até o `/rest`) no campo *URL do REST* da análise.

### Tabelas sem os campos de auditoria

A contagem depende dos campos `S_T_A_M_P_` e `I_N_S_D_T`. Quando uma tabela não tem esses campos, ela fica fora da
contagem e o Dashboard avisa quais são. Para criá-los, marque **"Criar os campos de auditoria nas tabelas que não
têm"** na *Nova análise* e rode de novo: a `zStampAPI` cria os campos na hora, só nas tabelas dos módulos escolhidos.

A criação precisa abrir a tabela em **modo exclusivo**, então rode fora do horário de uso. Os campos só registram
inclusões e alterações feitas **depois** de criados: o histórico anterior não é recuperado.

> **Ao alterar os fontes:** depois de mudar o `zStampAPI.prw`, compile e gere um novo `zStampAPI.ptm`
> para que o patch distribuído esteja igual ao código do repositório.

## Funcionalidades (resumo técnico)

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
| `zStampAPI.prw`, `zStampAPI.ptm` | Fonte ADVPL da API REST e o patch para aplicar no RPO do cliente |
| `deploy/` | Instalação na VPS (systemd + Nginx) e guia [`deploy/DEPLOY.md`](deploy/DEPLOY.md) |
| `tests/` | Testes (`pytest`) |
