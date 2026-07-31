# Project Context Map: context-forge-agent-rules

> **Notice for AI Agents**: This is an automatically generated Context Map representing the static topology of this codebase. Consult this map **BEFORE** reading or editing source files.

---

## 1. Tech Stack & Signals

- Standard / Unspecified Stack

---

## 2. High-Level Folder Topology

```text
context-forge-agent-rules/
├── hooks/
│   └── pre-commit-context-check.sh
├── scripts/
│   └── generate_context_map.py
├── skills/
│   ├── generate_architecture_diagram/
│   │   └── SKILL.md
│   ├── read_architecture_map/
│   │   └── SKILL.md
│   ├── scan_domain_context/
│   │   └── SKILL.md
│   ├── trace_dependencies/
│   │   └── SKILL.md
│   ├── update_context_map/
│   │   └── SKILL.md
│   └── validate_token_budget/
│       └── SKILL.md
├── subagents/
│   └── context-navigator.json
├── templates/
│   ├── context-map-template.md
│   └── domain-readme-template.md
├── context-map.md
└── README.md
```

---

## 3. Visual Architectural Diagram (Target Project)

```mermaid
graph TD
    Root["📦 context-forge-agent-rules Root"]
    Domain_0_hooks["🛡️ /hooks"]
    Domain_1_scripts["🛡️ /scripts"]
    Domain_2_skills["🛡️ /skills"]
    Domain_3_subagents["🛡️ /subagents"]
    Domain_4_templates["🛡️ /templates"]

    Root --> Domain_0_hooks
    Root --> Domain_1_scripts
    Root --> Domain_2_skills
    Root --> Domain_3_subagents
    Root --> Domain_4_templates
```

---

## 4. Bounded Contexts & Domain Boundaries

### Domain: `/hooks`
- **Path**: `hooks/`
- **Responsibility**: [Define primary responsibility for hooks]

### Domain: `/scripts`
- **Path**: `scripts/`
- **Responsibility**: [Define primary responsibility for scripts]

### Domain: `/skills`
- **Path**: `skills/`
- **Responsibility**: [Define primary responsibility for skills]

### Domain: `/subagents`
- **Path**: `subagents/`
- **Responsibility**: [Define primary responsibility for subagents]

### Domain: `/templates`
- **Path**: `templates/`
- **Responsibility**: [Define primary responsibility for templates]


---

## 5. Agent Execution Guidelines
1. **Read Map First**: Identify the directory associated with your task.
2. **Scan Domain**: Zoom into `<domain>/` and check for local `README.md` or exported types.
3. **Trace Dependencies**: Trace imports before modifying shared models across domain boundaries.
4. **Token Diet**: Do NOT load unneeded files into the LLM context window.
