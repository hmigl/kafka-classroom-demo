#!/usr/bin/env bash
set -euo pipefail

echo "==> Subindo Consumer 2 sem reiniciar a infraestrutura..."
docker compose --profile consumer2 up -d --build consumer-2

echo "==> Exibindo logs do Consumer 2. Ctrl+C encerra apenas os logs."
docker compose logs -f consumer-2
