# 🌁 ASC Bridge — Cabanga Iate Clube

Bridge de sincronização entre o **ASC Club** e as catracas **AlphaDigi/Sunell** com reconhecimento facial.

- Busca sócios e fotos da API do ASC Club a cada 20 segundos
- Envia as faces para as 4 catracas via HTTP
- Sincroniza placas de veículos (LPR) a cada 40 segundos
- Retenta automaticamente se uma catraca estiver offline

---

## ⚙️ Configuração inicial

### 1. Instalar dependências

```powershell
pip install -r requirements.txt
```

### 2. Configurar o arquivo `.env`

Copie o exemplo e preencha com as credenciais reais:

```powershell
copy .env.example .env
```

Edite o `.env`:

```env
ASC_CLUB_CLIENT_ID=seu_client_id
ASC_CLUB_CLIENT_SECRET=sua_senha
MOCK_API_MODE=false

DEVICE_USER=admin
DEVICE_PASS=sua_senha_das_catracas
CAMERAS_IPS=192.168.10.200,192.168.10.201,192.168.10.202,192.168.10.203
```

---

## 🚀 Iniciar o bridge

```powershell
python -m app.main
```

---

## 🔄 Reinício limpo completo (use quando travou ou quer sincronizar tudo do zero)

Execute os 3 comandos abaixo **em ordem**, com o bridge **parado**:

### Passo 1 — Matar o processo Python se estiver rodando

```powershell
Stop-Process -Name python -Force
```

Ou apenas pela porta 8000 (mais preciso):

```powershell
$p = Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess; if ($p) { Stop-Process -Id $p -Force; Write-Host "Processo $p encerrado." } else { Write-Host "Porta 8000 livre." }
```

### Passo 2 — Limpar fotos em cache (formato pode estar errado)

```powershell
Remove-Item -Path "faces_cache\*" -Force -ErrorAction SilentlyContinue
```

### Passo 3 — Resetar banco de dados local

```powershell
python -c "import sqlite3; conn=sqlite3.connect('mappings.db'); conn.execute('DELETE FROM face_records'); conn.execute('DELETE FROM sync_state'); conn.commit(); print('Banco limpo!')"
```

### Passo 4 — Iniciar novamente

```powershell
python -m app.main
```

> ⏳ Na primeira execução após limpeza, aguarde 1–2 minutos. O bridge vai baixar todos os sócios desde o início do histórico — isso é normal.

---

## 🔧 Comandos de diagnóstico (um por vez)

### Ver tabelas do banco de dados

```powershell
python -c "import sqlite3; conn=sqlite3.connect('mappings.db'); print([r[0] for r in conn.execute(\"SELECT name FROM sqlite_master WHERE type='table'\")])"
```

### Contar sócios salvos no banco local

```powershell
python -c "import sqlite3; conn=sqlite3.connect('mappings.db'); print('Faces:', conn.execute('SELECT COUNT(*) FROM face_records').fetchone()[0])"
```

### Ver checkpoint de sincronização atual

```powershell
python -c "import sqlite3; conn=sqlite3.connect('mappings.db'); [print(r) for r in conn.execute('SELECT * FROM sync_state')]"
```

### Deletar apenas o checkpoint de faces (sem apagar sócios)

```powershell
python -c "import sqlite3; conn=sqlite3.connect('mappings.db'); conn.execute('DELETE FROM sync_state'); conn.commit(); print('Checkpoint limpo!')"
```

### Deletar apenas a tabela de sócios (sem apagar checkpoint)

```powershell
python -c "import sqlite3; conn=sqlite3.connect('mappings.db'); conn.execute('DELETE FROM face_records'); conn.commit(); print('Faces removidas!')"
```

---

## 📋 O que cada tabela do banco faz

| Tabela | O que guarda | Quando limpar |
|---|---|---|
| `face_records` | Sócios já enviados para as catracas | Para reenviar tudo do zero |
| `sync_state` | Checkpoint de tempo da última sincronização | Quando quiser buscar o histórico todo |
| `plate_records` | Placas de veículos sincronizadas | Raramente necessário |
| `devices` | IPs das catracas registradas | Nunca (configuração fixa) |

---

## 🔁 Ciclo de sincronização (a cada 20s)

```
API ASC Club (/v1/sync/faces)
    ↓
Para cada sócio recebido:
    ├── Novo?              → Envia para catracas
    ├── Status mudou?      → Envia para catracas
    ├── Foto mudou?        → Envia para catracas
    └── Nada mudou?        → Ignora

Catraca responde:
    ├── ✅ Sucesso (statusCode 0) → Salva no banco local
    └── ❌ Falha               → NÃO salva → retenta em 20s
```

---

## 🚨 Tabela de erros comuns

| Erro | Causa | Solução |
|---|---|---|
| `statusCode: 4203` | Imagem com formato inválido (PNG enviado como JPEG) | Já corrigido — Pillow converte para JPEG real |
| `statusCode: -1` | Endpoint errado ou dados inválidos | Verificar endpoint Add vs Update |
| `Conexão recusada` | Catraca offline ou cabo desconectado | Verificar rede / reconectar cabo |
| `total=0` sempre | Checkpoint de tempo travado no futuro | Limpar `sync_state` (passo 3 acima) |
| `exit code 1` ao iniciar | Porta 8000 ocupada por processo antigo | Matar processo e reiniciar (passo 1 acima) |
| `401 Unauthorized` | Credenciais do ASC Club erradas | Verificar `client_id` e `client_secret` no `.env` |

---

## 🏗️ Arquitetura dos arquivos

```
asc_bridge/
├── app/
│   ├── main.py                # Ponto de entrada — inicia o bridge
│   ├── core/
│   │   └── config.py          # Variáveis de ambiente (.env)
│   ├── db/
│   │   └── local_db.py        # Modelos SQLite (SQLAlchemy)
│   └── services/
│       ├── asc_client.py      # Comunicação com API do ASC Club
│       ├── sync_worker.py     # Lógica de sincronização e envio às catracas
│       └── mapping_manager.py # Gerenciamento do banco local
├── faces_cache/               # Fotos convertidas para JPEG (gerado automaticamente)
├── mappings.db                # Banco SQLite local
├── .env                       # Credenciais (NÃO commitar no git)
├── .env.example               # Modelo do .env para compartilhar
└── requirements.txt           # Dependências Python
```

---

*Desenvolvido para o Cabanga Iate Clube — Recife/PE*
