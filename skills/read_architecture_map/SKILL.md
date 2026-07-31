---
name: read_architecture_map
description: Reads the root project map to understand high-level topology, tech stack, and module boundaries before reading any source code.
---

# `read_architecture_map`

## Overview
Use this skill at the beginning of any task to inspect the project's high-level architecture, module boundaries, and folder conventions.

## Parameters
*None*. This skill automatically locates and reads the project's root architecture map (`context-map.md` or `ARCHITECTURE.md`).

## Internal Rules & Guidelines
1. **Targeted Discovery Only**: This skill is strictly for understanding where components and domains live.
2. **No Premature Code Edits**: The agent is **strictly prohibited** from generating or modifying source code based solely on reading the architecture map.
3. **Token Conservation**: Never read full source files directly after running this skill. Use `scan_domain_context` to zoom into specific domain subdirectories.

## Standard Execution Workflow
1. Look for `context-map.md` in the project root directory.
2. If `context-map.md` is missing, run `scripts/generate_context_map.py` or execute `delegate_context_audit` to spawn the `context-navigator` subagent.
3. Extract:
   - Tech Stack & System Architecture.
   - Folder Topology & Bounded Contexts.
   - Global Architectural Constraints & Data Flow.
4. Determine which specific domain subfolder requires deeper inspection.

