#!/usr/bin/env bash
# Uso: ./demo.sh <sucesso|fraude|sem-saldo|concorrencia>
set -euo pipefail

URL="http://localhost:8000/transferencias"

transferir() {
  curl -sS -X POST "$URL" -H "Content-Type: application/json" \
    -d "{\"origem\": \"$1\", \"destino\": \"$2\", \"valor\": $3}"
  echo ""
}

case "${1:-}" in
  sucesso)      transferir A B 100 ;;
  fraude)       transferir A B 900 ;;
  sem-saldo)    transferir C A 50 ;;
  concorrencia) transferir A B 100 & transferir C A 50 & wait ;;
  *) echo "Uso: $0 <sucesso|fraude|sem-saldo|concorrencia>" >&2; exit 1 ;;
esac
