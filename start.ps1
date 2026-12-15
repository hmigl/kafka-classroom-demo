$ErrorActionPreference = "Stop"

Write-Host "==> Subindo Kafka, tópicos e os 3 processos..."
docker compose up -d --build

Write-Host "==> Logs dos processos (Ctrl+C encerra apenas os logs)."
docker compose logs -f transferencias antifraude contas
