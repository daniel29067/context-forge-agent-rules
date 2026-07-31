---
name: trace_dependencies
description: Traces how specific entities, database models, API endpoints, or UI components connect across repository boundaries before making changes.
---

# `trace_dependencies`

## Overview
Use this skill when modifying shared components, models, schemas, or utilities to analyze import/export relationships and prevent breaking changes across domains.

## Parameters
- `file_path` (string, required): The relative path of the target file (e.g., `backend/db/models.py`).
- `entity_name` (string, required): The class, function, type, or model name to trace (e.g., `User` or `useAuth`).

## Internal Rules & Guidelines
1. **Lightweight Graph Traversal**: Inspect only `import` / `export` statements and declaration references connected to `entity_name`.
2. **Minimal File Ingestion**: Read only the line ranges containing the imports and usage signatures in referencing files.
3. **Prevent Cascading Failures**: Verify if changes to `entity_name` impact external consumers (e.g., ETL pipelines, mobile app contracts, backend APIs).

## Standard Execution Workflow
1. Parse imports and exports in `file_path` for `entity_name`.
2. Search for references across domain boundaries.
3. Construct a minimal dependency list of affected files.
4. Prepare targeted edits only for the affected lines, avoiding full-file loads.
