param(
    [string]$Message = "Mensagem de teste ($(Get-Date -Format 'HH:mm:ss'))"
)

$body = @{ message = $Message } | ConvertTo-Json -Compress
$response = Invoke-RestMethod -Method Post -Uri http://localhost:8000/publish -ContentType "application/json; charset=utf-8" -Body $body
$response | ConvertTo-Json -Depth 3
