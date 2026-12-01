#!/bin/bash
# pre-commit-context-check.sh - Avisa si el mapa de contexto no existe o está viejo. NUNCA bloquea ni hace git add.
# Generador: $CONTEXT_FORGE_HOME/scripts/generate_context_map.py (o la ruta real del hook, si es symlink).
# Mapa: $CONTEXT_MAPS_DIR/<carpeta-del-repo>.md si existe; si no, ./context-map.md

SELF="${BASH_SOURCE[0]}"
[ -L "$SELF" ] && SELF="$(readlink "$SELF")"
HOME_DIR="${CONTEXT_FORGE_HOME:-$(cd "$(dirname "$SELF")/.." 2>/dev/null && pwd)}"
GEN="$HOME_DIR/scripts/generate_context_map.py"

if [ ! -f "$GEN" ]; then
    echo "⚠️  [Context Forge]: generador no encontrado (define CONTEXT_FORGE_HOME)."
    exit 0
fi

MAP="context-map.md"
if [ -n "$CONTEXT_MAPS_DIR" ] && [ -f "$CONTEXT_MAPS_DIR/$(basename "$PWD").md" ]; then
    MAP="$CONTEXT_MAPS_DIR/$(basename "$PWD").md"
fi

if [ ! -f "$MAP" ]; then
    echo "⚠️  [Context Forge]: no hay mapa de contexto."
    echo "💡 Genéralo: python3 $GEN --output \"\${CONTEXT_MAPS_DIR:-.}/$(basename "$PWD").md\""
else
    python3 "$GEN" --check-stale "$MAP" . | head -n 8
fi

exit 0
