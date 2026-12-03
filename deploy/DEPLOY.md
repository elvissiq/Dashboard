# Hospedando o Dashboard na VPS Oracle (sem Docker)

Arquitetura: **Nginx (HTTPS) → API Python (FastAPI/uvicorn) em 127.0.0.1:8501 (serviço systemd) → SQLite em `/opt/dashboard/data`**.
A mesma API entrega as telas em **Angular + PO UI**, que já vêm compiladas no repositório (`web/dist`), então a VPS **não precisa de Node**.
O Python 3.12 é instalado pelo `uv` dentro de `/opt/dashboard/.venv`, sem mexer no Python do sistema.
Consumo típico: 60 a 120 MB de RAM.

> **Atenção:** agora quem chama a API `zStampAPI` dos clientes é a VPS, e não mais o seu computador.
> A URL REST do Protheus de cada cliente precisa estar acessível pela internet a partir da VPS
> (IP público/porta liberada para o IP da VPS). Servidores acessíveis só por VPN ou rede interna não vão responder.

---

## 1. Escolher o endereço

Use um subdomínio novo, por exemplo `dashboard.seudominio.com.br`.
No painel do seu DNS, crie um registro **A** apontando esse nome para o **IP público** da VPS.
Confira com `nslookup dashboard.seudominio.com.br` (pode levar alguns minutos para propagar).

**Usando DuckDNS:** não precisa criar um domínio novo. Qualquer subdomínio de um domínio seu já aponta para o mesmo IP,
por exemplo `dashboard.protheus-vpsoracle.duckdns.org`. O certbot e o Google aceitam esse endereço normalmente.

## 2. Criar as credenciais do Google (login)

1. Acesse <https://console.cloud.google.com/> e crie um projeto (ex.: *Dashboard Controle de Uso*).
2. Menu **APIs e serviços → Tela de consentimento OAuth** (ou **Google Auth Platform**). Clique em **Começar**:
   - Nome do app: `Dashboard Controle de Uso`; e-mail de suporte: o seu.
   - Público: **Externo** (ou **Interno** se todos os usuários forem do mesmo Google Workspace).
   - Conclua. Em **Público**, clique em **Publicar app** (em "Teste" só os e-mails cadastrados como testadores entram).
     Como o app só pede nome, e-mail e foto, não é preciso verificação do Google.
3. Menu **Clientes** (ou **Credenciais → Criar credenciais → ID do cliente OAuth**):
   - Tipo: **Aplicativo da Web**.
   - **Origens JavaScript autorizadas:** `https://dashboard.protheus-vpsoracle.duckdns.org`
   - **URIs de redirecionamento autorizados:** `https://dashboard.protheus-vpsoracle.duckdns.org/oauth2callback`
   - Salve e copie o **ID do cliente** e a **Chave secreta do cliente**.

## 3. Liberar portas na Oracle Cloud

Como você já serve outros sites com HTTPS nessa VPS, as portas **80** e **443** provavelmente já estão liberadas. Se não estiverem:

- **Security List / NSG:** Console Oracle → *Networking → Virtual Cloud Networks → sua VCN → Security Lists → Default* →
  **Add Ingress Rules**: Source CIDR `0.0.0.0/0`, protocolo TCP, portas `80` e depois `443`.
- **Firewall da própria VPS:**
  - Ubuntu (imagem Oracle usa iptables):
    ```bash
    sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
    sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
    sudo netfilter-persistent save
    ```
  - Oracle Linux (firewalld):
    ```bash
    sudo firewall-cmd --permanent --add-service=http --add-service=https && sudo firewall-cmd --reload
    ```

**Não** abra a porta 8501: a API só escuta em `127.0.0.1` e é acessado pelo Nginx.

## 4. (Só na VPS de 1 GB) Criar swap

A instalação das bibliotecas pode estourar a memória da VM.Standard.E2.1.Micro. Crie 2 GB de swap uma vez:

```bash
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## 5. Instalar o Dashboard

```bash
sudo apt-get install -y git curl            # Oracle Linux: sudo dnf install -y git curl
git clone --depth 1 https://github.com/elvissiq/Dashboard.git /tmp/dashboard-inst
sudo bash /tmp/dashboard-inst/deploy/instalar_vps.sh
```

O script cria o usuário de sistema `dashboard`, baixa o código em `/opt/dashboard`, instala o Python 3.12 e as dependências e registra o serviço `dashboard`.

## 6. Configurar os segredos

Na primeira instalação o script pergunta:

- **E-mails** e **domínios** para restringir o acesso. Deixe os dois em branco para liberar qualquer conta Google:
  no primeiro login o Dashboard cria a conta do usuário com nome, e-mail e foto do Google, e cada usuário vê só os próprios clientes e análises.
- **Chave secreta do cliente OAuth** (`GOCSPX-...`) do passo 2.

O `client_id` e o endereço de retorno já vêm preenchidos, e o `cookie_secret` é gerado automaticamente.
Para mudar algo depois:

```bash
sudo nano /etc/dashboard.env                          # e-mails e domínios autorizados
sudo nano /opt/dashboard/.streamlit/secrets.toml      # credenciais do Google
sudo systemctl restart dashboard
```

Confira se está no ar:

```bash
sudo systemctl status dashboard --no-pager
curl -sI http://127.0.0.1:8501 | head -1     # deve responder HTTP/1.1 200
```

## 7. Publicar no Nginx com HTTPS

```bash
# Ubuntu/Debian
sudo cp /opt/dashboard/deploy/nginx-dashboard.conf /etc/nginx/sites-available/dashboard
sudo ln -s /etc/nginx/sites-available/dashboard /etc/nginx/sites-enabled/dashboard

# Oracle Linux
# sudo cp /opt/dashboard/deploy/nginx-dashboard.conf /etc/nginx/conf.d/dashboard.conf

sudo nginx -t && sudo systemctl reload nginx
```

> Se outro arquivo do seu Nginx já tiver um bloco `map $http_upgrade $connection_upgrade`,
> apague esse bloco do `dashboard` para evitar erro de "duplicate map".

Gere o certificado (o mesmo `certbot` que você já usa nos outros sites):

```bash
sudo certbot --nginx -d dashboard.protheus-vpsoracle.duckdns.org
```

O certbot adiciona o `listen 443 ssl` e o redirecionamento de HTTP para HTTPS automaticamente.
Se você usa outro método de certificado, adicione o bloco `listen 443 ssl` com seus certificados mantendo os mesmos `location`.

Abra `https://dashboard.protheus-vpsoracle.duckdns.org` e entre com sua conta Google. 🎉

## 8. Atualizar no futuro

```bash
sudo bash /opt/dashboard/deploy/instalar_vps.sh
```

Vindo da versão em Streamlit, é só rodar o mesmo comando: o serviço passa a usar a API nova na mesma porta,
o Nginx e o certificado continuam iguais, e os clientes e análises já cadastrados são mantidos.

Os dados (`/opt/dashboard/data`), o `secrets.toml` e o `/etc/dashboard.env` são preservados.

## Backup

Todo o histórico (clientes e análises) está em um único arquivo: `/opt/dashboard/data/dashboard.db`.

```bash
sudo apt-get install -y sqlite3   # Oracle Linux: sudo dnf install -y sqlite
sudo sqlite3 /opt/dashboard/data/dashboard.db ".backup '/home/ubuntu/dashboard-$(date +%F).db'"
```

## Problemas comuns

| Sintoma | Causa provável |
|---|---|
| Google mostra `redirect_uri_mismatch` | O endereço em `secrets.toml` não é idêntico ao cadastrado no Google (https, subdomínio, `/oauth2callback`). |
| Aparece "Interface não compilada" | A pasta `web/dist` não veio no código. Rode o `instalar_vps.sh` de novo. |
| "Acesso não autorizado" após o login | O e-mail não está em `ALLOWED_EMAILS`/`ALLOWED_DOMAINS`. Ajuste e rode `sudo systemctl restart dashboard`. |
| Falha de rede ao gerar análise | A VPS não alcança a URL REST do Protheus do cliente (veja o aviso no topo). |
| Ver logs | `sudo journalctl -u dashboard -f` |

## Desenvolvimento (no seu computador)

```bash
pip install -r requirements.txt
DEV_LOGIN_EMAIL=voce@exemplo.com uvicorn api.main:app --port 8501   # entra sem Google, só para testes
cd web && npm ci && npx ng build                                    # recompila as telas em web/dist
```

Depois de mudar as telas, rode o `ng build` e faça commit da pasta `web/dist` junto.
