# Guia de Sincronia de Convidados (AlphaDigi)

Este documento explica o funcionamento da sincronização de convidados entre o sistema ASC e o hardware AlphaDigi (Bridge).

## 1. O Problema Resolvido
O hardware AlphaDigi (catracas) trabalha com dois tipos de IDs:
- **PersonID**: Um valor puramente numérico (ex: 905805).
- **UniqueID**: Um valor alfanumérico (ex: "D1337-TEST").

Anteriormente, o Bridge usava apenas o ID numérico, o que causava conflitos e erros "4203" (Duplicidade) quando IDs reais do clube (como "V-1234") eram enviados.

## 2. A Solução (Versão Final)
A lógica atual implementa o **Dual-ID Strategy**:
1.  **Mapeamento Local**: O Bridge salva o convidado no banco SQLite local (`mappings.db`), vinculando o `guest_id` (interno) ao `external_id` (original da ASC).
2.  **UniqueID Alfanumérico**: Durante a sincronia, o Bridge envia o `external_id` (ex: "V-1337") no campo `UniqueID` da catraca. Isso permite que a catraca identifique univocamente a pessoa sem erros de conversão.
3.  **Limpeza Preventiva (Dual Delete)**: Antes de cadastrar qualquer rosto, o Bridge envia um comando de deleção para a catraca tentando apagar o ID antigo. Isso garante que a atualização seja sempre tratada como um "novo cadastro limpo", evitando o erro -1 de atualização.

## 3. Fluxo de Vida do Convidado
1.  **Captura**: O loop `run_sync_convites` (cada 120s) busca convidados na API do clube.
2.  **Injeção**: Os dados são salvos no banco e a foto é enviada para a catraca (Grupo 2 - Lista Branca).
3.  **Expiração**: O loop `run_expiration_watcher` (cada 60s) verifica quem já passou do horário.
4.  **Remoção**: O "Zelador" apaga o rosto da catraca e marca como expirado no banco.

## 4. Como Testar (Manual)
Caso a API do ASC esteja indisponível, você pode usar a **Rota de Debug**:
- **Endpoint**: `POST /debug/sync-guest`
- **Script**: `python test_debug_route.py`
- **Função**: Injeta um usuário fictício com foto real para validar se a catraca está abrindo e se o Zelador está limpando corretamente após o tempo definido.

## 5. Arquivos Chave:
- [sync_worker.py](file:///c:/Users/J.Gilberto/.gemini/antigravity/scratch/asc_bridge/app/services/sync_worker.py): Lógica de hardware e loops de sincronia.
- [main.py](file:///c:/Users/J.Gilberto/.gemini/antigravity/scratch/asc_bridge/app/main.py): Ponto de entrada e rotas de debug.
- [local_db.py](file:///c:/Users/J.Gilberto/.gemini/antigravity/scratch/asc_bridge/app/db/local_db.py): Definição da tabela `guest_records`.
