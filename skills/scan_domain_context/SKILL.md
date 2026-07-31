---
name: scan_domain_context
description: Focuses the agent's attention on a specific bounded context or subdirectory to understand its local rules, exported interfaces, and file structures.
---

# `scan_domain_context`

## Overview
Use this skill after identifying the relevant domain via `read_architecture_map`. It isolates context retrieval to a single subdirectory, preventing cross-domain token bloat.

## Parameters
- `directory_path` (string, required): The target subdirectory to inspect (e.g., `src/modules/auth` or `backend/db/`).

## Internal Rules & Guidelines
1. **Domain Boundary Isolation**: Restrict inspection solely to the specified directory and its immediate subdirectories.
2. **Metadata First**: Read domain-level README files (`README.md`, `DOMAIN.md`), interface declarations, or file listings within the target directory.
3. **No Unneeded Code Ingestion**: Do NOT load full implementations unless a specific function or file is confirmed to be the target of modification.

## Standard Execution Workflow
1. Verify `directory_path` exists within the workspace.
2. Read local domain documentation (e.g., `<directory_path>/README.md`).
3. Scan exported symbols, models, components, or API signatures within that domain.
4. If dependencies outside the domain are detected, trigger `trace_dependencies` before proceeding.
