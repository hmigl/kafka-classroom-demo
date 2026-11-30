#!/usr/bin/env bash
set -euo pipefail

MESSAGE="${1:-Mensagem de teste ($(date +%H:%M:%S))}"
ESCAPED_MESSAGE="${MESSAGE//\\/\\\\}"
ESCAPED_MESSAGE="${ESCAPED_MESSAGE//\"/\\\"}"

curl -sS -X POST http://localhost:8000/publish \
  -H "Content-Type: application/json" \
  -d "{\"message\": \"${ESCAPED_MESSAGE}\"}"
echo ""
