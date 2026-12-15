# Uso: .\demo.ps1 <sucesso|fraude|sem-saldo|concorrencia>
param([Parameter(Mandatory = $true)][ValidateSet("sucesso", "fraude", "sem-saldo", "concorrencia")][string]$Cenario)

$ErrorActionPreference = "Stop"
$Url = "http://localhost:8000/transferencias"

function Transferir($origem, $destino, $valor) {
    $corpo = @{ origem = $origem; destino = $destino; valor = $valor } | ConvertTo-Json
    Invoke-RestMethod -Method Post -Uri $Url -ContentType "application/json" -Body $corpo
}

switch ($Cenario) {
    "sucesso"      { Transferir "A" "B" 100 }
    "fraude"       { Transferir "A" "B" 900 }
    "sem-saldo"    { Transferir "C" "A" 50 }
    "concorrencia" {
        $jobs = @(
            Start-Job { Invoke-RestMethod -Method Post -Uri $using:Url -ContentType "application/json" -Body '{"origem":"A","destino":"B","valor":100}' }
            Start-Job { Invoke-RestMethod -Method Post -Uri $using:Url -ContentType "application/json" -Body '{"origem":"C","destino":"A","valor":50}' }
        )
        $jobs | Receive-Job -Wait -AutoRemoveJob
    }
}
