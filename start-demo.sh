#!/usr/bin/env bash
set -euo pipefail

echo "==> Subindo Kafka, Producer e Consumer 1..."
docker compose up -d --build

echo "==> Exibindo logs (Producer + Consumer 1). Ctrl+C encerra apenas os logs."
docker compose logs -f producer consumer-1
