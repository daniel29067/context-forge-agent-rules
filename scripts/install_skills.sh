#!/bin/bash
# install_skills.sh - Instala las skills de este repo con symlinks en los CLIs. Uso: install_skills.sh [--dry-run]
DRY=0; [ "$1" = "--dry-run" ] && DRY=1
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/../skills" && pwd)"
DESTS=("$HOME/.cursor/skills" "$HOME/.claude/skills" "$HOME/.agents/skills" "$HOME/.gemini/antigravity/skills")

run() { if [ $DRY = 1 ]; then echo "[dry-run] $*"; else "$@"; fi; }

for dest in "${DESTS[@]}"; do
    run mkdir -p "$dest"
    for skill in "$SRC"/*/; do
        name="$(basename "$skill")"
        target="$dest/$name"
        if [ -e "$target" ] && [ ! -L "$target" ]; then
            echo "⚠️  omitido (existe y no es symlink): $target"; continue
        fi
        run ln -sfn "${skill%/}" "$target"
    done
done
[ $DRY = 1 ] && echo "(dry-run: no se cambió nada)" || echo "✅ Skills enlazadas desde $SRC"
