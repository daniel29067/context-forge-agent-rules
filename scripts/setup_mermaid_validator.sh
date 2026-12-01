#!/bin/bash
# setup_mermaid_validator.sh - Instala @mermaid-js/mermaid-cli en ~/.local/share/context-forge-mmdc (idempotente).
# Usa el Google Chrome del sistema (PUPPETEER_SKIP_DOWNLOAD=1: no baja Chromium). Requiere node + npm.
set -e
D="${CONTEXT_FORGE_MMDC_DIR:-$HOME/.local/share/context-forge-mmdc}"
CHROME="${CHROME_PATH:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"

if [ -x "$D/node_modules/.bin/mmdc" ] && [ -f "$D/pptr.json" ]; then
    echo "✅ mmdc ya instalado en $D ($("$D/node_modules/.bin/mmdc" --version)). No se cambió nada."
    exit 0
fi
command -v npm >/dev/null || { echo "ERROR: falta npm (instala Node.js)"; exit 2; }
[ -x "$CHROME" ] || echo "⚠️  No encuentro Chrome en: $CHROME (define CHROME_PATH); mmdc no podrá renderizar hasta que exista."

mkdir -p "$D"; cd "$D"
[ -f package.json ] || npm init -y >/dev/null
[ -x node_modules/.bin/mmdc ] || PUPPETEER_SKIP_DOWNLOAD=1 npm install --no-audit --no-fund @mermaid-js/mermaid-cli
[ -f pptr.json ] || printf '{"executablePath":"%s","args":["--no-sandbox"]}\n' "$CHROME" > pptr.json
echo "✅ mmdc instalado en $D ($(node_modules/.bin/mmdc --version)). Valida con: python3 scripts/validate_mermaid.py <mapa>"
