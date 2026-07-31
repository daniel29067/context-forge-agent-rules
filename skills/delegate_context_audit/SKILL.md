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
1. **Subagent Offloading**: Spawns the subagent specified in `subagents/context-navigator.json` using `invoke_subagent`.
2. **Hook Execution**: Triggers `hooks/pre-commit-context-check.sh` to ensure `context-map.md` is synced before code commits.
3. **Context Window Savings**: Receives only a synthesized architectural summary back from the subagent, preserving prompt tokens in the primary agent context.

## Workflow
1. Invoke the `context-navigator` subagent.
2. The subagent executes `read_architecture_map`, `scan_domain_context`, and `trace_dependencies`.
3. Validate context map freshness using `hooks/pre-commit-context-check.sh`.
