Write-Host "==> Subindo Consumer 2 sem reiniciar a infraestrutura..." -ForegroundColor Cyan
docker compose --profile consumer2 up -d --build consumer-2

Write-Host "==> Exibindo logs do Consumer 2. Ctrl+C encerra apenas os logs." -ForegroundColor Green
docker compose logs -f consumer-2
