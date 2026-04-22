# Guia de Comandos: ASC Bridge

Este arquivo contém todos os comandos necessários para operar, diagnosticar e resetar o sistema, do mais simples ao mais complexo.

## 1. Operação Básica

### Iniciar o Bridge (Produção/Teste)
```powershell
python -m app.main
```

### Instalar Dependências
```powershell
pip install -r requirements.txt
```

---

## 2. Manutenção de Banco e Cache

### Limpar Banco de Dados (Zerar Sincronismo)
Este comando remove todos os registros sincronizados e limpa o timestamp, forçando um novo sync completo.
```powershell
python -c "import sqlite3; conn=sqlite3.connect('mappings.db'); conn.execute('DELETE FROM face_records'); conn.execute('DELETE FROM sync_state'); conn.commit(); print('Banco limpo!')"
```

### Limpar Cache de Fotos
Deleta todas as fotos processadas para a catraca.
```powershell
Remove-Item -Path "faces_cache\*" -Force -ErrorAction SilentlyContinue
```

---

## 3. Diagnóstico e Rede

### Verificar se a Porta 8000 está em uso
Útil quando o bridge não inicia por erro de porta ocupada.
```powershell
Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess
```

### Encerrar o Bridge à Força (Kill Process)
Se a porta 8000 estiver travada por um processo fantasma.
```powershell
$p = Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess; if ($p) { Stop-Process -Id $p -Force; Write-Host "Processo $p encerrado." }
```

### Testar Conectividade com a Catraca (Ping)
```powershell
ping 192.168.10.200
```

---

## 4. Git e Versionamento

### Verificar Status das Alterações
```powershell
git status
```

### Criar Branch para Nova Funcionalidade
```powershell
git checkout -b nome_da_funcionalidade
```

### Subir Alterações para a Nuvem
```powershell
git add .
git commit -m "Descricao da mudanca"
git push --set-upstream origin NOME_DA_BRANCH
```

---

## 5. Comandos Avançados (API)

### Forçar Limpeza Absoluta do Grupo 3 (Desvinculados)
Utilize este comando para limpar imediatamente a memória dos visitantes expirados nas catracas.
```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/v1/admin/hardware/wipe-group/3"
```

### Forçar Limpeza de Toda a Lista Branca (CUIDADO)
```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/v1/admin/hardware/wipe-group/2"
```

---
*Gerado automaticamente para apoio à equipe de operação.*
