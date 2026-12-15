#!/usr/bin/env bash
# Só rode com o sistema ocioso (sem transferências em andamento): mensagens pendentes
# nas caixas chegariam depois do reset com carimbos antigos.
set -euo pipefail

echo "==> Reiniciando os 3 processos (zera relógios e saldos)..."
docker compose restart transferencias antifraude contas

echo "==> Limpando o observer..."
until curl -sf -X POST http://localhost:8081/limpar >/dev/null; do sleep 1; done

echo "==> Reset concluído. Aguarde alguns segundos até os processos reconectarem ao Kafka."
