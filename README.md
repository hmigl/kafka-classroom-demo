# Demonstração Pub/Sub com Apache Kafka, Python e FastAPI

Demonstração enxuta de sistemas distribuídos utilizando **Apache Kafka em modo KRaft** (sem ZooKeeper), um **produtor HTTP em FastAPI** e **dois consumidores Python** totalmente dockerizados (compatível com Ubuntu Linux).

## Preparação (uma única vez no Ubuntu)

Garanta permissão de execução nos scripts:

```bash
chmod +x *.sh
```

## Scripts da Apresentação

| Script | O que faz |
| :--- | :--- |
| `./start-demo.sh` | Faz build e sobe **Kafka + Kafka UI + Producer + Consumer 1**, exibindo os logs em tempo real. |
| `./start-consumer2.sh` | Faz build e sobe o **Consumer 2** sem reiniciar a infra, exibindo os logs dele. |
| `./send.sh "texto"` | Envia uma mensagem para `POST http://localhost:8000/publish`. |
| `./stop-demo.sh` | Derruba todos os containers da demonstração. |

## Acessos Web durante a Demo

- **Kafka UI:** `http://localhost:8080`
  - **Topics → `demo-events` → Messages:** visualize as mensagens publicadas no tópico.
  - **Consumers:** acompanhe o `group-consumer-1` ativo no Momento 1 e o `group-consumer-2` surgindo dinamicamente no Momento 2.
- **Swagger do Produtor (FastAPI):** `http://localhost:8000/docs`

---

## Roteiro Rápido (3 terminais lado a lado)

### 1. Terminal 1 — Subir Kafka, Produtor e Consumidor 1
```bash
./start-demo.sh
```

### 2. Terminal 3 — Enviar mensagens (Momento 1)
```bash
./send.sh "Evento 1 - apenas consumer-1 ativo"
```
*(Também é possível enviar via Swagger em `http://localhost:8000/docs`.)*

### 3. Terminal 2 — Subir Consumidor 2 a quente (Momento 2)
Sem parar nada nos outros terminais:
```bash
./start-consumer2.sh
```

### 4. Terminal 3 — Enviar novas mensagens
```bash
./send.sh "Evento 2 - recebido por ambos os consumidores"
```
- O `consumer-2` usa `AUTO_OFFSET_RESET=latest` (recebe apenas novas mensagens a partir da sua entrada).
- `consumer-1` (`group-consumer-1`) e `consumer-2` (`group-consumer-2`) possuem grupos distintos, portanto **ambos** recebem todas as mensagens publicadas.

### 5. Encerrar tudo após a demo
```bash
./stop-demo.sh
```
