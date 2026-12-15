# Só rode com o sistema ocioso (sem transferências em andamento): mensagens pendentes
# nas caixas chegariam depois do reset com carimbos antigos.
$ErrorActionPreference = "Stop"

Write-Host "==> Reiniciando os 3 processos (zera relógios e saldos)..."
docker compose restart transferencias antifraude contas

Write-Host "==> Limpando o observer..."
while ($true) {
    try { Invoke-RestMethod -Method Post -Uri "http://localhost:8081/limpar" | Out-Null; break }
    catch { Start-Sleep -Seconds 1 }
}

Write-Host "==> Reset concluído. Aguarde alguns segundos até os processos reconectarem ao Kafka."
