# DOC: Zelador da Madrugada (Limpeza Automática de Hardware)

Este documento descreve o funcionamento do processo de manutenção automática que mantém a memória das catracas AlphaDigi limpas e otimizadas.

## Funcionamento Geral
O Bridge mantém um "trabalhador" (`run_nightly_cleanup_worker`) que monitora o relógio interno do servidor. 

*   **Horário de Execução:** 02:00 AM.
*   **Ação:** Limpeza Absoluta do **Grupo 3** (Visitantes Desvinculados/Expirados).
*   **Objetivo:** Garantir que o banco de dados interno da catraca não exceda o limite de rostos, o que causaria lentidão ou falha no reconhecimento facial.

## Lógica de Retentativa
O sistema foi projetado para ser resiliente:
1. Se às 02:00 AM uma catraca estiver offline, o sistema registrará um aviso (Warning).
2. O loop continuará tentando a cada minuto enquanto o relógio estiver em `02:xx`.
3. Se a limpeza falhar em todos os IPs naquele dia, o status não será marcado como "Concluído", disparando logs de alerta para intervenção técnica.

## Comandos Manuais (Admin)
Se você precisar limpar um grupo imediatamente sem esperar pelas 02:00 da manhã, você pode usar a API administrativa do Bridge:

### Limpar Grupo 3 Imediatamente
```http
POST http://localhost:8000/v1/admin/hardware/wipe-group/3
```

### Limpar Lista Branca (Cuidado!)
Se quiser limpar a lista inteira de sócios ativos da memória da catraca (Grupo 2):
```http
POST http://localhost:8000/v1/admin/hardware/wipe-group/2
```

> [!CAUTION]
> A limpeza manual da Lista Branca (Grupo 2) fará com que todos os sócios fiquem bloqueados até que o próximo ciclo de sincronização (`run_sync_faces`) os envie novamente para a catraca.

## Logs de Monitoramento
Você pode acompanhar o processo nos logs do sistema procurando por:
- `[ZELADOR] ⏰ Hora da limpeza (02:00 AM). Iniciando...`
- `[CLEANUP] ✅ Grupo 3 limpo com sucesso no IP 192.168.10.200`
- `[ZELADOR] ✅ Limpeza diária concluída com sucesso.`

---
*Assinado: Antigravity - Módulo de Gestão de Convidados v1.0*
