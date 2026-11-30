Write-Host "==> Subindo Kafka, Producer e Consumer 1..." -ForegroundColor Cyan
docker compose up -d --build

Write-Host "==> Exibindo logs (Producer + Consumer 1). Ctrl+C encerra apenas os logs." -ForegroundColor Green
docker compose logs -f producer consumer-1
