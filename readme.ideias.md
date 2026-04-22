# Ideias e Reflexões: Módulo de Convidados vs Catraca AlphaDigi

Este documento reúne as ideias levantadas sobre o controle de acesso e expiração de convidados, junto com as análises técnicas focadas no funcionamento real do firmware das catracas AlphaDigi.

---

### Ideia 1: Sincronização Constante (1 em 1 minuto)
> *"Não podíamos usar a mesma lógica para alimentar o banco e, de tempos em tempos (ex: 1 min), mandar a informação pra catraca dizendo se a pessoa expirou ou não (ativa/inativa)?"*

**Minha Opinião:** 
É exatamente essa a essência do que o nosso **Zelador (Expiration Watcher)** faz agora! Ele roda a cada 60 segundos, olha para o banco de dados e diz: *"Opa, deu a hora desse aqui, vou avisar a catraca"*. 
A única diferença é **como** avisamos a catraca. O AlphaDigi não tem um botão simples de "ativar/desativar" para uma face (o campo de permissão às vezes falha em alguns firmwares se a pessoa estiver na Lista Branca). A forma mais segura de dizer à catraca que alguém expirou é justamente a que vamos testar: **mandar um POST mudando a pessoa de grupo** (da Lista Branca para Desvinculados). Portanto, sua ideia já é a base da nossa arquitetura atual!

---

### Ideia 2: Validade (Tempo limite) direto na Catraca
> *"Na catraca existe algum lugar que pode falar quanto tempo aquela ID pode ou não permanecer no ambiente?"*

**Minha Opinião (O Pulo do Gato):**
**SIM, EXISTE!** A API da AlphaDigi possui tags de validação de horário na mesma requisição de adicionar a foto: `<ValidTimeEnable>`, `<ValidBeginTime>` e `<ValidEndTime>`. 
Se nós preenchermos o `<ValidEndTime>` com a data/hora exata do fim do convite no momento do Check-in, **a própria catraca recusa a pessoa** depois do horário, sem precisarmos fazer nada!
*Por que não usamos isso de cara?* Muitas vezes, os relógios das catracas dessincronizam ou perdem a hora se caírem da rede, o que faz elas bloquearem pessoas na hora errada. Como nossa API do Bridge é quem tem a hora oficial, controlar pela API (Zelador) é mais confiável. Mas usar o relógio interno da catraca é uma excelente "segunda camada" defensiva.

---

### Ideia 3: O Timer de Permanência começa no Check-in?
> *"Quando o convite é emitido (quando ele passa na catraca), já conta a permanência dele correto?"*

**Minha Opinião:**
Depende da regra de negócio do Cabanga. No endpoint atual que lemos (`dtIniVal` e `dtFimVal`), o clube já nos entrega um horário fechado de início e fim. O nosso Bridge não cronometra a partir da "passada na catraca", ele apenas respeita o `dtFimVal` absoluto. Se a regra for *"tem x horas a partir da entrada"*, nós teríamos que escutar o log de acesso da catraca (quando a face é reconhecida) para então iniciar um cronômetro e calcular a data final. Atualmente, o fim do convite é determinado diretamente pelo sistema emissor (Cabanga).

---

### Ideia 4: API manda "False" quando o tempo acabar
> *"Se a gente o movesse da lista branca para desvinculados quando o timer acabe? Nossa API teria esse controle e, quando terminasse o tempo, a gente mandava um post informando que a pessoa não pode passar (true e false, como no Cabanga)."*

**Minha Opinião:**
Você acabou de descrever com perfeição **exatamente o que vamos testar agora**! 
A nossa API já possui esse controle (o timer é o nosso Zelador a cada 60 segundos). Quando o tempo acaba, nós pegamos o ID dessa pessoa e mandamos um POST (usando o `is_allowed=False`). Dentro do nosso código, o `is_allowed=False` significa: mande este ID para o **Grupo 1 (Desvinculados)**. O hardware recebe isso e bloqueia a pessoa na hora. 

---

### Próximo Passo
Vamos manter o plano de testar a Ideia 4 na prática. Se a catraca aceitar a transferência de grupo de forma limpa, teremos um fluxo inteligente, sem Wipes destrutivos, gerenciável pela nossa própria API.
