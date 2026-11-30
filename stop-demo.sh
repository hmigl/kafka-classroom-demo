#!/usr/bin/env bash
set -euo pipefail

echo "==> Encerrando todos os containers da demonstração..."
docker compose --profile consumer2 down
