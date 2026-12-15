$ErrorActionPreference = "Stop"

Write-Host "==> Encerrando todos os containers..."
docker compose down
