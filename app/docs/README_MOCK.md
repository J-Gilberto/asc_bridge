# Guia Rápido: Teste Mock com 222 Sócios

Este guia explica como testar o Bridge usando dados locais (sem depender da API oficial) para validar o comportamento com grandes volumes de dados.

## Passo 1: Configuração do Ambiente
Abra seu arquivo `.env` e certifique-se de que a seguinte linha está presente:
```bash
MOCK_API_MODE=true
```

## Passo 2: Gerar os Dados de Teste
Abra o terminal e execute o script para criar 222 usuários inicialmente **inativos**:
```bash
python app/scripts/generate_mass_test.py false
```
*Isto criará o arquivo `test_data/mock_faces.json`.*

## Passo 3: Iniciar o Bridge
Inicie o serviço do Bridge:
```bash
python -m app.main
```
**O que observar nos logs:**
- Você verá o Bridge lendo 222 registros.
- Ele salvará a foto base64 em `faces_cache/`.
- Ele enviará para as câmeras como `GroupID: 3` (Bloqueado).

## Passo 4: Testar a Transição (Liberar Acesso)
Com o Bridge ainda rodando em um terminal:
1. Abra o arquivo `test_data/mock_faces.json`.
2. Use o comando de "Localizar e Substituir" (Ctrl+H no VS Code).
3. Substitua `"ativo": false` por `"ativo": true`.
4. Salve o arquivo.

## Passo 5: Verificar a Sincronia Automática
Aguarde alguns segundos (o intervalo configurado em `SYNC_INTERVAL_SECONDS`).
**O que observar nos logs:**
- O Bridge dirá que encontrou 222 registros atualizados.
- Ele enviará novos comandos para as catracas mudando para `GroupID: 2` (Liberado).

---
**Nota**: Para voltar ao modo real, basta mudar `MOCK_API_MODE=false` no `.env`.
