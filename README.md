# 🌁 ASC Bridge - Cabanga Iate Clube

Este projeto é um "Bridge" (Ponte) desenvolvido para integrar o sistema de gerenciamento em nuvem **ASC Club** com os dispositivos de reconhecimento facial da **IP Media** (Alphadigi).

## 🚀 Finalidade do Projeto

O objetivo principal é garantir que a base de rostos autorizados nas câmeras esteja sempre em sincronia com o banco de dados do clube, sem intervenção manual. O sistema realiza a leitura de rostos autorizados (Lista Branca) e remove aqueles que perderam o acesso ou foram desativados (Lista Negra).

---

## 📂 Arquivos Principais

Aqui está uma explicação detalhada de cada engrenagem deste sistema:

### 1. `main.py` 🎮
É o coração do aplicativo. Ele inicia os serviços, carrega as configurações e mantém o loop principal de execução. É quem coordena a orquestra.

### 2. `asc_api.py` 🔐
Este arquivo lida com toda a comunicação com a "Nuvem" do ASC Club.
- Faz o login usando seu `client_id` e `client_secret`.
- Busca a lista de pessoas autorizadas e suas fotos.
- Informa ao clube quando alguém passa pela câmera.

### 3. `mapping.py` 🗺️
O arquivo de banco de dados (SQLite).
- Ele guarda um "mapa" para que o sistema saiba que o "ID 45" na câmera corresponde ao "Sócio João" no sistema do clube.
- Garante que, se você trocar de câmera, o sistema saiba reconstruir os IDs.

### 4. `config.py` ⚙️
Centraliza todas as variáveis sensíveis e configurações. Ele lê o arquivo `.env` para que as senhas não fiquem expostas no código principal.

### 5. `scripts/test_json_sync.py` 🧪
Uma ferramenta de teste manual. Permite que você pegue um arquivo JSON (como o que você me enviou) e force o envio das fotos para as câmeras para testar a comunicação.

---

## 🧠 Lógica de Listas (Branca e Negra)

Entendendo sua dúvida sobre a sincronização de 10-20 segundos:

- **Lista Branca (Autorizados)**: O Bridge consulta a API do clube. Se houver um sócio novo ou com foto atualizada, ele gera o comando XML `SetFace` e envia para a câmera.
- **Lista Negra (Inativos/Bloqueados)**: Se a API do clube informar que um usuário está com `ativo: false`, o Bridge identifica isso e envia um comando `DeleteFace` para a câmera. Assim, o rosto é removido da memória do equipamento e o acesso é negado instantaneamente.
- **Intervalo de Polling**: Configuramos para consultar a cada XX segundos. Isso mantém a câmera sempre atualizada sem "estressar" o processador do equipamento IP Media.

---

## 🐧 Preparado para Linux

O sistema foi escrito em **Python 3** e utiliza **SQLite**, o que significa que ele é 100% compatível com servidores Linux.
- **Banco de Dados**: O arquivo `mappings.db` pode ser movido entre Windows e Linux sem perda de dados.
- **Configuração**: Basta manter o arquivo `.env` na mesma pasta do projeto.

---

## 🛠️ Como executar (Modo Teste)

Para testar o envio de um JSON para as câmeras:
```bash
python scripts/test_json_sync.py nome_do_seu_arquivo.json --ips 192.168.10.200,192.168.10.201
```

---

*Desenvolvido com foco em estabilidade e segurança para o Cabanga Iate Clube.*
