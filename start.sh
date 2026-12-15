#!/usr/bin/env bash
set -euo pipefail

echo "==> Subindo Kafka, tópicos, os 3 processos e o observer..."
docker compose up -d --build

echo "==> Logs dos processos (Ctrl+C encerra apenas os logs)."
docker compose logs -f transferencias antifraude contas observer
