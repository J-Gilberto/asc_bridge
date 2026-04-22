# Especificação Técnica: Módulo de Convidados (Check-in Facial)

Este documento detalha o funcionamento planejado para o módulo de convidados do `asc-bridge`.

## 1. Objetivo
Gerenciar o acesso de convidados ao Cabanga Iate Clube de forma autônoma, utilizando a pré-lista da API oficial do Cabanga e realizando a ativação biométrica localmente na portaria.

## 2. Fluxo de Operação

### A. Sincronização de Pré-lista
O Bridge consulta o endpoint `GET /v1/access/convites` periodicamente para baixar nomes e períodos de validade (`dtIniVal` / `dtFimVal`).

### B. Cadastro na Portaria (Front-end)
1. O porteiro localiza o nome do convidado na lista.
2. É realizada a captura da **Foto Facial** e registro do **Documento de Identificação**.
3. O Bridge salva esses dados no banco local e gera um `externalId` único.

### C. Ativação via Hardware
1. O Bridge envia o rosto e nome para as catracas (`AddPersonInfo`).
2. O convidado é alocado no **Grupo 2 (Lista Branca)**.

### D. Controle de Validade Automático
O sistema monitora o tempo real:
- **Expiração:** Assim que passar o horário `dtFimVal`, o Bridge move o convidado para o **Grupo 3 (Bloqueado/Entrada Negada)** no hardware.
- **Reativação:** Caso o mesmo convidado receba um novo convite no futuro, o Bridge apenas o move de volta para o **Grupo 2** (não precisa tirar foto novamente).

## 3. Arquitetura Técnica

### Banco de Dados (SQLite)
Extensão do banco `mappings.db` para incluir:
- `guest_records`: Nome, Documento, Hash da Foto, ID Visitante, numConv, dtIni, dtFim.

### Armazenamento de Fotos
- Fotos salvas localmente em `faces_cache/guests/`.
- As fotos **não** são enviadas para a API do Cabanga (armazenamento 100% soberano no Bridge).

## 4. Decisões Estratégicas (Decision Log)
1. **Grupo 3 vs Deleção:** Optamos por manter o cadastro no hardware (Grupo 3) após a expiração para agilizar reconhecimentos futuros e evitar o custo de re-processamento de imagens.
2. **Independência de Rede:** O controle de acesso facial funciona offline após o check-in inicial, garantindo resiliência se o link com a internet cair.

---
*Documento gerado para apresentação à equipe técnica.*
