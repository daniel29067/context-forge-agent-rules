#!/bin/bash
# pre-commit-context-check.sh - Ensures context-map.md exists and is updated before committing

MAP_FILE="context-map.md"

if [ ! -f "$MAP_FILE" ]; then
    echo "⚠️  [Context Forge Warning]: No context-map.md found in project root."
    echo "💡 Generating context-map.md automatically using scripts/generate_context_map.py..."
    python3 scripts/generate_context_map.py || python scripts/generate_context_map.py
    git add "$MAP_FILE"
else
    echo "✅ [Context Forge]: context-map.md is present."
fi

exit 0
