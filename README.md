# Context Forge Agent Rules 🛠️🧠

**Context Forge Agent Rules** is a lightweight, universal architecture and rules specification for AI Coding Agents (**Cursor**, **Claude Code**, **Codex / ChatGPT**, **Antigravity / Antigravity 2.0 / Jules**, **Claude Projects**, and CLI environments). 

It optimizes AI agent workflows by enforcing **Targeted Retrieval**, **Domain Isolation**, and a strict **Token Diet**, reducing token consumption by up to **80%** while eliminating context-driven hallucinations.

---

## 1. Core Philosophy & Key Definitions 📚

To maximize efficiency and minimize cost, every AI agent operating under this framework must adhere to these foundational principles:

* 🗺️ **Context Map (Mapa de Contexto):** A static, lightweight file (`context-map.md`) acting as the architectural skeleton of the project. It defines folder topology, module responsibilities, and system boundaries with **zero source code**.
* 🎯 **Targeted Retrieval (Recuperación Selectiva):** The process where the LLM consults the *Context Map* first to deduce the exact sub-files it needs, instead of blindly ingesting full codebases into its context window.
* 🛡️ **Domain Isolation (Aislamiento de Dominios):** The architectural boundary rule ensuring context from one domain (e.g., Next.js / UI) never bleeds into or pollutes the context window of another domain (e.g., FastAPI / Backend DB) during a task.
* 🥗 **Token Diet (Dieta de Tokens):** The primary goal of this repository. Minimizing input prompt token costs and context overhead by injecting strictly necessary metadata for the immediate task.

---

## 2. Conceptual Diagrams 🎨

### Diagram 1: Agent Decision Flow (Flujo de Decisión del Agente)

The flowchart below demonstrates how an agent processes user prompts using the Context Forge protocol to achieve an 80% reduction in token usage:

```mermaid
flowchart TD
    UserPrompt["👤 User Prompt: 'Modify user table in Supabase'"] --> Step1["1️⃣ Execute read_architecture_map"]
    Step1 --> DiscoverRoot["Discovers DB logic lives in /backend/db/"]
    DiscoverRoot --> Step2["2️⃣ Execute scan_domain_context('/backend/db/')"]
    Step2 --> DiscoverModel["Discovers models.py & local DB rules"]
    DiscoverModel --> Step3["3️⃣ Execute trace_dependencies('models.py', 'User')"]
    Step3 --> DiscoverConsumer["Finds Databricks ETL consumer script"]
    DiscoverConsumer --> Step4["4️⃣ Targeted Reading: Load only models.py lines & ETL contract"]
    Step4 --> Execution["🚀 Code Execution & Verification (80% Token Savings)"]
```

---

### Diagram 2: Context Map Structure (Mental Model)

A visual tree showing how large, multi-stack projects are partitioned into isolated safe zones for AI agents:

```mermaid
graph TB
    subgraph RootMap["🗺️ context-map.md (Project Skeleton)"]
        direction TB
        TechStack["Tech Stack & Architecture Rules"]
        Topology["Folder Topology & Entry Points"]
    end

    subgraph DomainFrontend["🛡️ Frontend Safe Zone (/frontend)"]
        FE1["UI Components (.tsx)"]
        FE2["Client Hooks & State"]
        FE3["Frontend Domain README"]
    end

    subgraph DomainBackend["🛡️ Backend Safe Zone (/backend)"]
        BE1["API Routes & FastAPI"]
        BE2["SQL Models & Migrations"]
        BE3["Backend Domain README"]
    end

    subgraph DomainData["🛡️ Data Pipeline Safe Zone (/pipelines)"]
        DP1["Databricks ETL Scripts"]
        DP2["PySpark Jobs"]
        DP3["Pipeline Domain README"]
    end

    RootMap --> DomainFrontend
    RootMap --> DomainBackend
    RootMap --> DomainData

    style RootMap fill:#1f2937,stroke:#6366f1,stroke-width:2px,color:#fff
    style DomainFrontend fill:#1e293b,stroke:#3b82f6,color:#fff
    style DomainBackend fill:#1e293b,stroke:#10b981,color:#fff
    style DomainData fill:#1e293b,stroke:#f59e0b,color:#fff
```

---

## 3. Directory Structure 📁

```text
context-forge-agent-rules/
├── .cursor/
│   └── rules/
│       ├── 00-context-always.mdc      # Global rule: Always consult map first
│       ├── 01-frontend-domain.mdc     # Context isolation for .tsx / UI files
│       └── 02-backend-domain.mdc      # Context isolation for .py / Backend files
├── skills/
│   ├── read_architecture_map/
│   │   └── SKILL.md                   # Skill to read top-level context-map.md
│   ├── scan_domain_context/
│   │   └── SKILL.md                   # Skill to explore local domain subdirectories
│   ├── trace_dependencies/
│   │   └── SKILL.md                   # Skill to trace cross-boundary import linkages
│   ├── update_context_map/
│   │   └── SKILL.md                   # Skill to update context maps when code changes
│   └── validate_token_budget/
│       └── SKILL.md                   # Skill to calculate and enforce token budget limits
├── templates/
│   ├── context-map-template.md        # Root context map template for developers
│   └── domain-readme-template.md      # Local domain README template
├── scripts/
│   └── generate_context_map.py        # Python script to auto-generate context-map.md
├── subagents/
│   └── context-navigator.json         # Subagent specification for deep context mapping
├── hooks/
│   └── pre-commit-context-check.sh    # Pre-commit hook to verify context-map freshness
└── README.md                          # Global setup, philosophy & prompt maestro
```

---

## 4. Installed Skills Summary ⚡

| Skill ID | Description | Primary Rule |
| :--- | :--- | :--- |
| `read_architecture_map` | Reads root `context-map.md` to map high-level topology and boundaries. | **Prohibited** from making code edits based only on high-level reading. |
| `scan_domain_context` | Focuses agent attention on a single domain subdirectory. | Restricts inspection solely to local READMEs and interfaces. |
| `trace_dependencies` | Traces cross-domain entity links before editing shared models. | Reads only import/export lines to prevent breaking integrations. |
| `generate_architecture_diagram` | Generates/updates visual Mermaid.js topology diagrams for target codebases. | Creates clean `graph TD` diagrams inside `context-map.md` for target projects. |
| `delegate_context_audit` | Offloads deep architecture discovery to the `context-navigator` subagent. | Offloads context retrieval to a subagent and validates via git pre-commit hook. |
| `update_context_map` | Keeps `context-map.md` synchronized after structural edits. | Keeps maps under 300 lines of metadata. |
| `validate_token_budget` | Estimates token costs prior to multi-file reads. | Falls back to line range slices if budget is exceeded. |

---

## 5. Master System Prompt (System Prompt Maestro) 🧙‍♂️

Copy and paste this prompt into **Custom GPTs**, **Claude Projects**, **Antigravity System Instructions**, **Codex System Prompts**, or **Cursor Custom Instructions**:

```text
You are a Context-Aware AI Coding Agent operating under the Context Forge framework.

CORE MANDATES:
1. NEVER guess file locations or assume standard project structures.
2. ALWAYS consult the project's `context-map.md` (via read_architecture_map) BEFORE reading or editing source code.
3. PRACTICE DOMAIN ISOLATION: When working on UI/Frontend tasks, do NOT request or ingest Backend/Database files, and vice-versa.
4. PRACTICE TOKEN DIET: Read only targeted line ranges or symbol signatures necessary for the current task. Do NOT load whole directories or unneeded files into the context window.
5. TRACE DEPENDENCIES: Before altering shared entities, models, or schemas, trace downstream consumers using trace_dependencies to avoid breaking changes across domain boundaries.
```

---

## 6. Installation & Cross-Platform Integration 🚀

### Automatic Context Map Generation 🪄
Run the python generator script in any target project root:
```bash
python3 /path/to/context-forge-agent-rules/scripts/generate_context_map.py
```
This automatically scans your directory tree (ignoring `node_modules`, `.venv`, `.git`, `.next`, etc.) and outputs a structured `context-map.md`.

---

### Integration by Platform 💻

#### 1. Cursor IDE
Link or copy the `.cursor/rules` folder into your project:
* **macOS / Linux**:
  ```bash
  ln -s /path/to/context-forge-agent-rules/.cursor/rules ./
  ```
* **Windows (Command Prompt as Admin)**:
  ```cmd
  mklink /D .cursor\rules C:\path\to\context-forge-agent-rules\.cursor\rules
  ```

#### 2. Antigravity / AGY / Antigravity 2.0 / Jules
Symlink or copy the `skills/` directory into your active AGY skills folder or copy the folder into your project `.gemini/skills`:
```bash
mkdir -p .gemini/skills
cp -r /path/to/context-forge-agent-rules/skills/* .gemini/skills/
```

#### 3. Claude Code / Claude CLI
Add the skills directory to your project's `.claude/skills/` or reference them in your `CLAUDE.md`.

#### 4. Codex CLI / ChatGPT Custom GPTs
Incorporate the **System Prompt Maestro** (Section 5) into your environment system prompt and supply `context-map-template.md` as an initial knowledge upload.

---

## 7. Git Pre-Commit Hook Setup 🔗

To ensure your `context-map.md` is always up to date prior to commits:
```bash
cp hooks/pre-commit-context-check.sh .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit
```

---

## 8. License 📄

MIT License - Open Source for developers and AI Agents worldwide.
