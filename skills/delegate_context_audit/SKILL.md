---
name: delegate_context_audit
description: Delegates deep repository architecture analysis to the context-navigator subagent and validates freshness with the pre-commit context hook.
---

# `delegate_context_audit`

## Overview
Use this skill when facing large or unknown codebases to spawn the `context-navigator` subagent. The subagent independently explores folder topologies, traces entity linkages, and verifies `context-map.md` freshness via `hooks/pre-commit-context-check.sh`.

## Parameters
- `target_domain` (string, optional): Specific directory to audit (default: root project directory).

## Internal Rules & Guidelines
1. **Subagent Offloading**: Spawns the subagent specified in `subagents/context-navigator.json` si tu CLI tiene mecanismo de subagentes (Agent/Task, `@agent`, etc.); si no existe, ejecuta los pasos inline en el mismo agente.
2. **Hook Execution**: Corre `generate_context_map.py --check-stale <mapa>` (el hook `pre-commit-context-check.sh` solo avisa, no bloquea).
3. **Context Window Savings**: Receives only a synthesized architectural summary back from the subagent, preserving prompt tokens in the primary agent context.

## Workflow
1. Si el CLI soporta subagentes, lanza `context-navigator`; si no, ejecuta los pasos 2-3 inline.
2. The subagent executes `read_architecture_map`, `scan_domain_context`, and `trace_dependencies`.
3. Valida frescura con `--check-stale` (o `hooks/pre-commit-context-check.sh`).
