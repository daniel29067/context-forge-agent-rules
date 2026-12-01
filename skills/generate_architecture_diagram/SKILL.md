---
name: generate_architecture_diagram
description: Generates or updates a visual Mermaid.js architectural topology diagram for the target repository to help human developers and AI agents understand system boundaries.
---

# `generate_architecture_diagram`

## Overview
Use this skill when introducing new modules, performing system-wide refactoring, or onboarding to a new codebase to generate or update a Mermaid.js diagram representing the target project's architecture.

## Parameters
- `target_directory` (string, optional): Root or domain directory to analyze (default: project root).
- `output_format` (string, optional): Diagram type (`flowchart`, `graph TD`, `C4`, default: `graph TD`).

## Internal Rules & Guidelines
1. **Targeted Abstraction**: Diagram bounded contexts, top-level domains, and key data paths. Do NOT plot every individual source code file.
2. **Mermaid Standards**: Output valid Mermaid.js syntax inside ` ```mermaid ` blocks.
3. **Embed in Context Map**: In v3.1 maps put it in the section `Diagrama de arquitectura / flujo de datos` (flowchart) or `Diagramas de secuencia` (sequenceDiagram) of the map; the folder diagram no longer exists. Follow the Mermaid rules of `fill_context_map` (simple ids, quoted labels, real names) and finish with `python3 scripts/validate_mermaid.py <map>` until exit 0.

## Execution Steps
1. Scan top-level directories and module imports using `read_architecture_map` and `trace_dependencies`.
2. Construct node relationships between domains (e.g., UI -> API -> DB).
3. Append or update the Mermaid diagram block in `context-map.md`.
