$ErrorActionPreference = "Stop"

Write-Host "==> Subindo Kafka, tópicos, os 3 processos e o observer..."
docker compose up -d --build

Write-Host "==> Logs dos processos (Ctrl+C encerra apenas os logs)."
docker compose logs -f transferencias antifraude contas observer
