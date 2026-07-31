---
name: update_context_map
description: Synchronizes and updates context-map.md whenever new modules, domain boundaries, or architectural decisions are added to the repository.
---

# `update_context_map`

## Overview
Use this skill after creating new domain folders, introducing new database models, changing key tech stacks, or altering data flows to ensure `context-map.md` remains accurate.

## Parameters
- `changed_domain` (string, optional): Specific domain or directory updated.
- `summary_of_changes` (string, required): Brief description of structural changes made.

## Internal Rules & Guidelines
1. **Metadata Only**: Never include source code implementations in `context-map.md`.
2. **Keep It Lean**: Ensure `context-map.md` remains under 300 lines for maximum token efficiency.
3. **Automated Refresh Option**: Run `python scripts/generate_context_map.py` or trigger `hooks/pre-commit-context-check.sh` prior to git commits when structural refactoring is extensive.

