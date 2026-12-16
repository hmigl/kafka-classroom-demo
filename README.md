# Banco Distribuído com Relógios Lógicos (Apache Kafka + Python)

Projeto prático de **Fundamentos de Sistemas Distribuídos (FSD 2026.2)**: **3 microsserviços independentes** de um domínio bancário (`transferencias`, `antifraude` e `contas`) trocam mensagens assíncronas via **Apache Kafka**. Cada processo mantém seu próprio **Relógio de Lamport** e **Relógio Vetorial** em memória, enquanto um **4º serviço observador** (`observer`) registra os eventos fora do algoritmo e exibe em tempo real o diagrama espaço-tempo, a tabela de eventos e as relações de causalidade (`→`) e concorrência (`∥`).

---

## Arquitetura

```text
   dashboard ──:8081──► observer ──┐ repasse HTTP
   curl ──────────:8000────────────┤
                                   ▼
                         ┌────────────────┐
                         │ transferencias │  P0
                         └─┬──▲──────▲──┬─┘
                           │  │      │  │
             ┌─────────────┘  │      │  └─────────────┐
             │  ┌─────────────┘      └─────────────┐  │
             ▼  │                                  │  ▼
        ┌────────────┐                         ┌────────────┐
   P1   │ antifraude │                         │   contas   │  P2
        └────────────┘                         └────────────┘

   todos os serviços ──(registro de cada evento)──► clock-events ──► observer ──SSE──► dashboard
```

- **Setas para baixo:** `TransferenciaSolicitada` em multicast para `antifraude.inbox` e `contas.inbox`; depois da decisão, `Efetivar` ou `Liberar` só para `contas.inbox`.
- **Setas para cima:** `AnaliseConcluida` e `ReservaConcluida` em `transferencias.inbox`.
- **Disparos HTTP:** o dashboard só fala com o `observer` (`:8081`), que repassa `POST /transferencias` e `/gerador` ao `transferencias`; scripts e `curl` podem chamar a porta `8000` direto.

### Serviços

| Serviço | Índice no vetor | HTTP | Papel |
| :--- | :---: | :--- | :--- |
| `transferencias` | `0` | `:8000` (`POST /transferencias`, `POST`/`GET /gerador`, `/docs`) | Orquestra a transferência e decide o resultado final |
| `antifraude` | `1` | — | Analisa o risco (`valor > 800` ou `origem == destino` → `Suspeita`) |
| `contas` | `2` | — | Mantém saldos em memória (`A = 1000`, `B = 500`, `C = 0`), bloqueia, efetiva ou libera |
| `observer` | — *(fora do vetor)* | `:8081` (dashboard, `/events`, `/stream`, `/limpar`; `POST /transferencias` e `GET`/`POST /gerador` repassados ao `transferencias`) | Event store (JSONL) e visualização em tempo real |
| `kafka` | — | — | Broker Apache Kafka em modo KRaft (1 nó, sem ZooKeeper) |
| `kafka-init` | — | — | Cria os 4 tópicos explicitamente e encerra |
| `kafka-ui` | — | `:8080` | Inspeção visual dos tópicos e mensagens do broker |

- `antifraude` e `contas` **não expõem HTTP**: toda comunicação acontece exclusivamente por mensagens no Kafka.
- O `observer` **não participa do algoritmo**: não tem posição no vetor e emitir registros para `clock-events` nunca altera `L` nem `V`.
- **Sem memória compartilhada**: cada serviço roda em seu próprio contêiner Docker com sua cópia independente de `common/`.

### Tópicos Kafka

| Tópico | Partições | Consumidor (`group_id`) |
| :--- | :---: | :--- |
| `transferencias.inbox` | 1 | `transferencias` |
| `antifraude.inbox` | 1 | `antifraude` |
| `contas.inbox` | 1 | `contas` |
| `clock-events` | 1 | `observer` |

### Nota sobre FIFO e Multicast

- **Ordem FIFO das caixas:** os tópicos são criados pelo `kafka-init` com `KAFKA_AUTO_CREATE_TOPICS_ENABLE=false` e **1 partição cada**, o que garante entrega FIFO em cada caixa de entrada. **Os relógios lógicos não dependem disso**: as regras de atualização de Lamport e Vetorial permanecem válidas mesmo que mensagens cheguem fora de ordem ou com atrasos arbitrários.
- **Multicast como evento único:** quando `transferencias` envia `TransferenciaSolicitada` simultaneamente para `antifraude` e `contas`, é executado **um único `send()`** no relógio — gerando um único incremento de `L` e `V[0]` — e **o mesmo carimbo** (`lamport` e `vetor`) é enviado para ambos os destinatários.

---

## Tecnologias

- **Python 3.12**
- **Apache Kafka 3.9.0** (modo KRaft) + **Kafka UI v0.7.2**
- **FastAPI 0.115** + **Uvicorn 0.34** (`transferencias` e `observer`)
- **kafka-python-ng 2.2.3** (cliente Kafka)
- **HTML + JavaScript + SVG puros** (sem bundler/build) + **Server-Sent Events (SSE)** no dashboard do `observer`
- **Docker** e **Docker Compose**
- **pytest** e **Node.js** (`node --test`) para testes unitários sem Docker

---

## Passo a passo para executar

### Pré-requisitos

- Docker e Docker Compose instalados e em execução.
- `curl` (no Linux) ou PowerShell (no Windows).

### Linux

1. **(Uma única vez)** garanta permissão de execução nos scripts:
   ```bash
   chmod +x start.sh demo.sh reset.sh stop.sh
   ```

2. **Suba o ambiente** (build + Kafka + criação de tópicos + 3 serviços + observer):
   ```bash
   ./start.sh
   ```
   *(O script exibe os logs coloridos dos serviços em tempo real. Pressione `Ctrl+C` para sair apenas dos logs sem derrubar os contêineres.)*

3. **Em outro terminal, dispare um cenário:**
   ```bash
   ./demo.sh sucesso
   ```

4. **Acompanhe no navegador:**
   - **Dashboard (Observer):** `http://localhost:8081`
   - **Swagger (`transferencias`):** `http://localhost:8000/docs`
   - **Kafka UI:** `http://localhost:8080`

5. **Resete o estado entre demonstrações** *(somente com o sistema ocioso)*:
   ```bash
   ./reset.sh
   ```

6. **Encerre tudo ao final:**
   ```bash
   ./stop.sh
   ```

### Windows (PowerShell)

1. **Suba o ambiente:**
   ```powershell
   .\start.ps1
   ```
   *(Se o PowerShell bloquear a execução de scripts locais, execute antes `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.)*

2. **Em outro terminal PowerShell, dispare um cenário:**
   ```powershell
   .\demo.ps1 sucesso
   ```

3. **Acompanhe no navegador:**
   - **Dashboard (Observer):** `http://localhost:8081`
   - **Swagger (`transferencias`):** `http://localhost:8000/docs`
   - **Kafka UI:** `http://localhost:8080`

4. **Resete o estado entre demonstrações** *(somente com o sistema ocioso)*:
   ```powershell
   .\reset.ps1
   ```

5. **Encerre tudo ao final:**
   ```powershell
   .\stop.ps1
   ```

### Cenários pré-definidos

Disponíveis nos scripts (`./demo.sh <cenario>` / `.\demo.ps1 <cenario>`) e como botões no dashboard:

| Cenário | Transferência | Resultado esperado (após o reset) |
| :--- | :--- | :--- |
| `sucesso` | `A → B` (`100`) | `Aprovada` + `SaldoReservado` → `Efetivar` → **concluída** |
| `fraude` | `A → B` (`900`) | `Suspeita` + `SaldoReservado` → `Liberar` → **cancelada** |
| `sem-saldo` | `C → A` (`50`) | `Aprovada` + `SaldoInsuficiente` → **cancelada** (sem envio) |
| `concorrencia` | `sucesso` + `sem-saldo` juntos | Os dois resultados acima em paralelo, com eventos concorrentes entre fluxos |

### Variáveis de ambiente

Configuráveis antes de subir o compose (os delays sempre rodam **fora** do lock dos relógios):

| Variável | Padrão | Efeito |
| :--- | :---: | :--- |
| `DELAY_PROCESSAMENTO` | `0.5-3.0` s | Intervalo aleatório antes de cada evento interno de processamento |
| `DELAY_ENVIO` | `0.0-1.0` s | Intervalo aleatório antes de cada publicação no Kafka |
| `GERADOR_DURACAO_MAX` | `300` s | Teto da `duracao` aceita pelo [gerador automático](#gerador-automático-modo-carga) |

---

## Regras dos relógios lógicos

Toda a lógica dos relógios está centralizada em [`common/clocks.py`](common/clocks.py), protegida por `threading.Lock`, retornando o estado `(L_antes, L_depois, V_antes, V_depois)` de forma atômica:

- **Evento interno (`internal`)**: `L = L + 1` e `V[i] = V[i] + 1`
- **Evento de envio (`send`)**: mesma regra do evento interno; retorna `(L, V)` para carimbar o envelope (em multicast, chamado uma única vez)
- **Evento de recebimento (`receive(Lm, Vm)`)**: `L = max(L, Lm) + 1`, `V[k] = max(V[k], Vm[k])` para todo `k`, e depois `V[i] = V[i] + 1`

```python
# common/clocks.py
class LogicalClocks:
    def __init__(self, process_index: int, n: int):
        self._i = process_index
        self._lock = threading.Lock()
        self._L = 0
        self._V = [0] * n

    def internal(self):
        with self._lock:
            L0, V0 = self._L, list(self._V)
            self._L += 1
            self._V[self._i] += 1
            return L0, self._L, V0, list(self._V)

    def send(self):
        # Multicast é um único envio: um só incremento, mesmo carimbo para todos.
        return self.internal()

    def receive(self, Lm: int, Vm: list[int]):
        with self._lock:
            L0, V0 = self._L, list(self._V)
            self._L = max(self._L, Lm) + 1
            self._V = [max(a, b) for a, b in zip(self._V, Vm)]
            self._V[self._i] += 1
            return L0, self._L, V0, list(self._V)
```

### Comparação de Relógios Vetoriais

A função `compare(Va, Vb)` determina a relação causal entre dois eventos (e a mesma regra é aplicada no JavaScript do dashboard):

```python
# common/clocks.py
def compare(Va: list[int], Vb: list[int]) -> str:
    """→ se Va precede Vb, ← se Vb precede Va, = se iguais, ∥ se concorrentes."""
    le = all(a <= b for a, b in zip(Va, Vb))
    ge = all(a >= b for a, b in zip(Va, Vb))
    if le and ge:
        return "="
    if le:
        return "→"
    if ge:
        return "←"
    return "∥"
```

### Acoplamento com mensagens

Em [`common/messaging.py`](common/messaging.py), o wrapper `Processo` garante que nenhuma mensagem saia ou entre sem atualizar os relógios:

- `enviar(...)`: aplica `DELAY_ENVIO`, chama `clocks.send()`, carimba `lamport`/`vetor` no envelope, registra em `clock-events` e publica em `<destino>.inbox` de cada destinatário.
- `entregar(env, handler)`: chama `clocks.receive(env["lamport"], env["vetor"])`, registra em `clock-events` e **só depois** invoca o handler de negócio.
- `interno(...)`: aplica `DELAY_PROCESSAMENTO` (quando aplicável), chama `clocks.internal()` e registra em `clock-events`.

---

## Execução de referência (saída esperada)

Executando `./reset.sh` (ou `.\reset.ps1`) seguido de `./demo.sh sucesso` (ou `.\demo.ps1 sucesso`), os valores de `L` e `V` produzidos são determinísticos (com exceção de `T#3`, que depende de qual resposta chega primeiro em `transferencias`):

| Evento | `L` | `V` (`[T, A, C]`) |
| :--- | :---: | :--- |
| `T#1` interno (valida a requisição) | `1` | `[1,0,0]` |
| `T#2` envio multicast `TransferenciaSolicitada` | `2` | `[2,0,0]` |
| `A#1` recebe · `A#2` analisa · `A#3` envia `AnaliseConcluida` | `3 · 4 · 5` | `[2,1,0] · [2,2,0] · [2,3,0]` |
| `C#1` recebe · `C#2` bloqueia · `C#3` envia `ReservaConcluida` | `3 · 4 · 5` | `[2,0,1] · [2,0,2] · [2,0,3]` |
| `T#3` recebe a 1ª resposta | `6` | `[3,3,0]` *(se A chegar antes)* ou `[3,0,3]` *(se C chegar antes)* |
| `T#4` recebe a 2ª resposta | `7` | `[4,3,3]` *(igual nas duas ordens)* |
| `T#5` decide · `T#6` envia `Efetivar` | `8 · 9` | `[5,3,3] · [6,3,3]` |
| `C#4` recebe `Efetivar` · `C#5` efetiva (debita A, credita B) | `10 · 11` | `[6,3,4] · [6,3,5]` |

---

## Exemplo de saída

### Logs no terminal

Cada processo imprime uma linha colorida por evento (cinza = interno, azul = envio, verde = recebimento). No `docker compose logs`, cada linha vem prefixada pelo nome do contêiner (`antifraude  | ...`):

```text
[transferencias] INTERNO     valida a requisição | L: 0→1 | V: [0,0,0]→[1,0,0]
[transferencias] ENVIO       msg=d94945 TransferenciaSolicitada → antifraude, contas | L: 1→2 | V: [1,0,0]→[2,0,0]
[antifraude] RECEBIMENTO msg=d94945 TransferenciaSolicitada ← transferencias | L: 0→3 | V: [0,0,0]→[2,1,0]
[antifraude] INTERNO     analisa o risco → Aprovada | L: 3→4 | V: [2,1,0]→[2,2,0]
[antifraude] ENVIO       msg=b25044 AnaliseConcluida → transferencias | L: 4→5 | V: [2,2,0]→[2,3,0]
[contas] RECEBIMENTO msg=d94945 TransferenciaSolicitada ← transferencias | L: 0→3 | V: [0,0,0]→[2,0,1]
[contas] INTERNO     bloqueia o saldo → SaldoReservado | L: 3→4 | V: [2,0,1]→[2,0,2]
[contas] ENVIO       msg=0639fe ReservaConcluida → transferencias | L: 4→5 | V: [2,0,2]→[2,0,3]
[transferencias] RECEBIMENTO msg=b25044 AnaliseConcluida ← antifraude | L: 2→6 | V: [2,0,0]→[3,3,0]
[transferencias] RECEBIMENTO msg=0639fe ReservaConcluida ← contas | L: 6→7 | V: [3,3,0]→[4,3,3]
[transferencias] INTERNO     decide → concluida | L: 7→8 | V: [4,3,3]→[5,3,3]
[transferencias] ENVIO       msg=6ab666 Efetivar → contas | L: 8→9 | V: [5,3,3]→[6,3,3]
[contas] RECEBIMENTO msg=6ab666 Efetivar ← transferencias | L: 5→10 | V: [2,0,3]→[6,3,4]
[contas] INTERNO     debita A e credita B (100.0) | L: 10→11 | V: [6,3,4]→[6,3,5]
```

### Dashboard (`http://localhost:8081`)

O dashboard exibe em tempo real:
1. **Diagrama espaço-tempo (SVG)** com 3 linhas horizontais (`transferencias`, `antifraude`, `contas`), eventos coloridos por tipo, rótulos `L=… [..]`, setas de envio → recebimento (incluindo as duas pontas do multicast), janela deslizante com pausa/rolagem e toggle **"ordenar por Lamport"**.
2. **Exploração causal interativa** (1 clique para passado/futuro causal, 2 cliques para comparar vetores posição a posição e filtro "destacar transferência").
3. **Controles de disparo** (botões de cenário, formulário livre e toggle do gerador automático).
4. **Tabela de eventos** ao vivo com processo, tipo, descrição, `msg_id`, `L antes→depois`, `V antes→depois` e `transferencia_id`.

O mesmo cenário `sucesso` da [execução de referência](#execução-de-referência-saída-esperada), com `antifraude` respondendo primeiro (`Tn`, `An` e `Cn` são os eventos `T#n`, `A#n` e `C#n` da tabela; cada diagonal é uma mensagem, do envio até o recebimento):

```text
transferencias  ────T1────T2───────────────────T3──T4────T5────T6─────────────────────
                          │╲                  ╱   ╱              ╲
                          │ ╲                ╱   ╱                ╲
                          │  ╲              ╱   ╱                  ╲
antifraude      ──────────┼───A1────A2────A3───╱────────────────────╲─────────────────
                           ╲                  ╱                      ╲
                            ╲                ╱                        ╲
                             ╲              ╱                          ╲
contas          ──────────────C1────C2────C3────────────────────────────C4────C5──────
```

#### Diagrama espaço-tempo e evolução dos relógios

![Diagrama espaço-tempo dos relógios lógicos no dashboard](docs/imagens/grafico-relogios.png)

O print acima mostra duas transferências `sucesso` seguidas, logo depois do `reset` (`t-d3fcacf6eff6` e `t-f966acd37fd7`), com **ordenar por Lamport** ligado:
- **Controles no topo:** botões dos 4 cenários, formulário livre *Nova transferência*, o toggle do **gerador** (intervalo, duração e estado), pausa/janela/rolagem do diagrama, o checkbox **ordenar por Lamport** e o filtro **destacar transferência**.
- **Multicast (`→`):** o envio em `transferencias` (`L=2 [2,0,0]`, círculo azul) dispara setas para `antifraude` (`L=3 [2,1,0]`) e `contas` (`L=3 [2,0,1]`, círculos verdes).
- **Concorrência (`∥`):** enquanto `antifraude` analisa o risco (`L=4 [2,2,0]`), `contas` bloqueia o saldo (`L=4 [2,0,2]`) em paralelo: os vetores são incomparáveis (`2 > 0` na posição 1 e `0 < 2` na posição 2).
- **Convergência e efetivação:** nesta execução a resposta de `contas` chegou primeiro (`L=6 [3,0,3]`), depois a de `antifraude` (`L=7 [4,3,3]`); `transferencias` decide (`L=8 [5,3,3]`) e envia `Efetivar` (`L=9 [6,3,3]`) para `contas` debitar e creditar (`L=10 [6,3,4]` → `L=11 [6,3,5]`), exatamente como na [execução de referência](#execução-de-referência-saída-esperada).
- **Segunda transferência:** os relógios continuam de onde pararam (`L=10 [7,3,3]` em `transferencias`), e o recebimento em `antifraude` salta de `L=5` para `L=12 [8,4,3]` pela regra `max(L, L_msg) + 1`.

#### Tabela de passo a passo da execução

![Tabela de passo a passo da execução no dashboard](docs/imagens/tabela-runtime.png)

A tabela ao vivo detalha cada evento na ordem em que chega ao `observer`, exibindo `processo`, `tipo` (colorido), `descrição`, `msg_id`, transição de `L antes→depois`, `V antes→depois` e `transferência`:
- **Primeira transferência (`t-d3fcacf6eff6`, estado inicial zerado):** reproduz a [execução de referência](#execução-de-referência-saída-esperada) do cenário `sucesso`, começando em `[0,0,0]→[1,0,0]` (`T#1`), fazendo o multicast com o mesmo `msg_id` (`29dfb7`) para `antifraude` e `contas`, recebendo primeiro `ReservaConcluida` (`[2,0,0]→[3,0,3]`) e depois `AnaliseConcluida` (`[3,0,3]→[4,3,3]`), até a efetivação final em `contas` (`L: 10→11`, `V: [6,3,4]→[6,3,5]`).
- **Segunda transferência (`t-f966acd37fd7`):** mostra a continuidade dos relógios em memória entre transferências consecutivas (sem reset), partindo do estado acumulado (`L: 9→10`, `V: [6,3,3]→[7,3,3]`).

---

## Como achar um `→` e um `∥` no dashboard

1. Execute o reset (`./reset.sh` ou `.\reset.ps1`) com o sistema ocioso e aguarde os serviços reconectarem.
2. Abra `http://localhost:8081` e dispare o cenário **`sucesso`** (`./demo.sh sucesso` ou pelo botão no dashboard).
3. Se preferir inspecionar com calma, clique em **pausar** (ou ative **ordenar por Lamport**).
4. **Encontrando causalidade (`a → b`):**
   - Clique em **`transferencias:2`** (`L=2 [2,0,0]`, envio multicast de `TransferenciaSolicitada`) e depois em **`antifraude:1`** (`L=3 [2,1,0]`, recebimento).
   - O painel mostra **`transferencias:2 → antifraude:1`**, pois `[2,0,0] ≤ [2,1,0]` em todas as posições e estritamente menor na posição `1` (`0 < 1`).
   - Com 1 clique em `transferencias:2`, toda a cadeia causal até `contas:5` fica destacada como futuro causal.
5. **Encontrando concorrência (`a ∥ b`):**
   - Clique em **`antifraude:2`** (`L=4 [2,2,0]`, análise de risco) e depois em **`contas:2`** (`L=4 [2,0,2]`, bloqueio de saldo).
   - O painel mostra **`antifraude:2 ∥ contas:2`**, pois os vetores são incomparáveis: na posição `1` temos `2 > 0`, mas na posição `2` temos `0 < 2`. Como `antifraude` e `contas` nunca trocam mensagens diretamente, esses dois eventos são sempre concorrentes.
   - *(Extra)* Dispare **`concorrencia`** para observar também eventos concorrentes entre duas transferências distintas.

---

## Procedimento de reset

O estado dos relógios (`L`, `V`) e dos saldos (`A=1000`, `B=500`, `C=0`) existe apenas em memória. Para voltar ao estado inicial de forma reprodutível:

- **Linux:** `./reset.sh`
- **Windows:** `.\reset.ps1`

O script faz duas etapas:
1. Executa `docker compose restart transferencias antifraude contas` (zerando relógios e saldos).
2. Chama `POST http://localhost:8081/limpar` no `observer` (truncando o histórico JSONL e limpando a tela dos clientes conectados).

> **Aviso importante:** só execute o `reset` com o sistema **ocioso** (sem transferências em andamento e com o gerador desligado). Caso contrário, mensagens pendentes nos tópicos do Kafka chegariam depois do reinício carregando carimbos antigos.
>
> O botão **"limpar visualização"** no dashboard executa apenas `POST /limpar` no `observer` — ele **não** zera relógios nem saldos dos processos.

---

## Gerador automático (modo carga)

Para gerar um fluxo contínuo de transferências aleatórias entre `A`, `B` e `C` (exercitando aprovações, suspeitas de fraude e saldo insuficiente pelo mesmo fluxo normal):

- **Via dashboard:** use o toggle do gerador, configurando **intervalo**, **duração** (obrigatória, até `GERADOR_DURACAO_MAX`, padrão `300` s) e acompanhando a **contagem regressiva**.
- **Via API (`transferencias` em `:8000`):**
  ```bash
  # Ligar por 60 segundos com intervalo entre 1 e 3 segundos
  curl -X POST http://localhost:8000/gerador \
    -H "Content-Type: application/json" \
    -d '{"ligado": true, "intervalo": "1-3", "duracao": 60}'

  # Consultar estado e tempo restante
  curl http://localhost:8000/gerador

  # Desligar manualmente
  curl -X POST http://localhost:8000/gerador \
    -H "Content-Type: application/json" \
    -d '{"ligado": false}'
  ```

- `intervalo` usa o formato `min-max` em segundos, com `0.1 <= min <= max` (ex.: `1-3`); fora disso a API responde `422`.
- O gerador começa **desligado por padrão** e **desliga sozinho** ao final da `duracao`.
- Pedir para ligar um gerador que já está ligado devolve `409` e não reinicia a rodada em andamento: desligue antes para mudar intervalo ou duração.
- O dashboard não fala direto com a porta `8000`: o `observer` repassa `GET`/`POST /gerador` ao `transferencias`.

> **Aviso sobre reprodutibilidade:** depois de ligar o gerador, os valores exatos de `L`, `V` e saldos da [execução de referência](#execução-de-referência-saída-esperada) **deixam de valer até o próximo `reset`** (as relações estruturais `→` e `∥` dentro de cada transferência continuam válidas).

---

## Testes automatizados (sem Docker)

Instale as dependências de desenvolvimento e rode o `pytest`:

```bash
pip install -r requirements-dev.txt
python -m pytest -v
```

Os testes cobrem:
- as fórmulas dos relógios de Lamport e Vetorial, `compare` e concorrência com múltiplas threads;
- a execução de referência nas duas ordens de chegada em `transferencias` e o fluxo completo das regras de negócio;
- a API do `transferencias` e o gerador automático (validação, teto de duração, `409` ao religar, desligamento no fim da duração);
- os endpoints, o store e os repasses HTTP do `observer`;
- o JavaScript do dashboard: layout do diagrama, exploração causal, toggle do gerador, paridade entre o `compare` do Python e o do JS, e validade do script da página.

Os testes de JavaScript rodam com o `node` e são **pulados** (aparecem como `skipped`) quando ele não está instalado.

---

## Uso de ferramentas de IA generativa

Em conformidade com as regras de integridade acadêmica da disciplina, declaramos que **a escrita do código-fonte foi delegada a ferramentas de IA generativa** (Claude, da Anthropic, e Gemini, do Google), incluindo os microsserviços, os Dockerfiles, o `docker-compose.yml`, o dashboard e os testes.

O trabalho de concepção e decisão foi da equipe, desde o início do projeto:

- **Especificação e planejamento:** a equipe escreveu a especificação do sistema e a dividiu em tickets (GitHub Issues), que guiaram cada etapa da implementação.
- **Decisões de projeto:** domínio bancário com 3 processos, Kafka como transporte, multicast como um único evento de envio, observador fora do algoritmo, travas para evitar condição de corrida nos relógios, entre outras.
- **Revisão e validação:** cada mudança entrou por pull request revisado pela equipe, com apoio de ferramentas de IA na revisão, e foi checada com a suíte de testes automatizados e com a [execução de referência](#execução-de-referência-saída-esperada).

A equipe entende e é capaz de explicar cada trecho do código, em especial a implementação das regras de Lamport e dos Relógios Vetoriais ([`common/clocks.py`](common/clocks.py)) e o acoplamento dos relógios às mensagens ([`common/messaging.py`](common/messaging.py)), como demonstrado no vídeo.
