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
│   ├── fill_context_map/
│   │   └── SKILL.md                   # Skill to fill TODO(agent) sections of a map
│   ├── update_context_map/
│   │   └── SKILL.md                   # Skill to update context maps when code changes
│   └── validate_token_budget/
│       └── SKILL.md                   # Skill to calculate and enforce token budget limits
├── templates/
│   ├── context-map-template.md        # Root context map template for developers
│   └── domain-readme-template.md      # Local domain README template
├── scripts/
│   ├── generate_context_map.py        # Map generator v3.2 (--output, --check-stale, --list-todo, --check-diagrams, --batch)
│   ├── context_sections.py            # Auto sections (routes, DB + ER diagram, services, files, deploy + diagram, git, stats)
│   ├── validate_mermaid.py            # Validates the ```mermaid blocks of a map (+annex): real mmdc or light fallback
│   ├── setup_mermaid_validator.sh     # Installs mermaid-cli in ~/.local/share/context-forge-mmdc (idempotent)
│   └── install_skills.sh              # Symlink skills into CLIs (--dry-run)
├── tests/                             # unittest suite for the generator
├── projects.example.tsv               # Example list for --batch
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
| `generate_architecture_diagram` | Generates/updates visual Mermaid.js topology diagrams for target codebases. | Draws the flowchart / sequence diagrams of a map (real names, valid Mermaid) and validates them. |
| `delegate_context_audit` | Offloads deep architecture discovery to the `context-navigator` subagent. | Offloads context retrieval to a subagent and validates via git pre-commit hook. |
| `update_context_map` | Mandatory end-of-job step: check stale, regenerate auto sections, edit affected ones. | Keeps maps under 350 lines of metadata. |
| `fill_context_map` | Fills `TODO(agent)` sections and draws the mandatory diagrams reading only README/configs/entrypoints. | Read-only on the repo; writes to `--output`; must end with `validate_mermaid.py` exit 0. |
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
This automatically scans your directory tree (ignoring `node_modules`, `.venv`, `.git`, `.next`, etc.) and outputs a structured `context-map.md` (see Section 7 for shared maps and all flags).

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

## 7. Shared Context Maps (mapas compartidos) 🗺️

Maps live **outside** the repos in a shared folder (`CONTEXT_MAPS_DIR`), one file per project: `$CONTEXT_MAPS_DIR/<project>.md`. Bots **read the map first**, then send work to a code CLI; after each job they refresh it.

```bash
export CONTEXT_FORGE_HOME=/path/to/context-forge-agent-rules
export CONTEXT_MAPS_DIR=~/shared/context-maps
```

### Generator flags
| Flag | Effect |
| :--- | :--- |
| `target` | Repo to map (default: cwd). Read-only. Uses `git ls-files` (respects `.gitignore`), falls back to a directory walk. |
| `--output PATH` | Write the map there (+ `<stem>.anexo.md` next to it); **nothing is written in the repo**. Existing map: only auto blocks are regenerated, filled sections are kept, missing v3 sections are added with `TODO(agent)`. |
| `--stdout` | Print the main map (no files written unless `--output`; no annex). |
| `--name`, `--owner` | Project name and owner bot (front matter). |
| `--max-lines N` | Main-map budget, default **350** (was 300; the annex keeps its 700-line cap). The annotated tree takes what is left (50-70 lines); if still over, list sizes shrink, then the folder Mermaid is dropped. |
| `--tree-lines N` | Cap of the "Estructura del proyecto" tree in the main map, default 70 (floor 50 when there is material; the deeper tree always goes to the annex). |
| `--check-stale MAP` | Compare the map's `commit` vs repo HEAD, list changed commits/files/top-level dirs/config+routes+models files. **Also detects structure drift**: compares the paths of the `auto:structure` tree (folders of 1st-2nd level + key files; annex tree if present) with the repo's current tree and lists `+ new` / `- gone` paths (a move shows as both). Filled purposes are ignored here (that is `--list-todo`). Exit 0 fresh, 1 stale or drifted, 2 error. |
| `--list-todo MAP` | Print the sections still carrying `<!-- TODO(agent) -->` **and** the tree entries still ending in `# TODO(agent)` (`TODO(árbol)` in the main map, `TODO(árbol, anexo)` for the annex) **and** the mandatory diagrams that are missing or empty (flowchart / sequenceDiagram or `N/A:`). Exit 1 if any, 0 if none, 2 error. |
| `--check-diagrams MAP [--light]` | Validate every ```` ```mermaid ```` block of the map and its annex (`scripts/validate_mermaid.py`). Exit 0 valid, 1 invalid blocks, 2 error. `--light` forces the node-free validator. |
| `--batch LIST.tsv --out-dir DIR` | One map + annex per project + `DIR/README.md` index; also suggests related maps (same remote org / owner bot / parent folder / name prefix). |
No flags = writes `target/context-map.md` (+ `context-map.anexo.md`) in the repo (backwards compatible).

### Map format v3
A map is a **main file (<= 350 lines, always read whole)** plus an **optional annex `<project>.anexo.md` (<= 700 lines, opened only when needed)** in the same directory. Everything auto-generated is *metadata only* (names, paths, types): never source code, never secret values (`.env`, `*.pem`, `*.key`, `service-account*`, `.secrets/` are never opened; `.env.example` is read for **names** only). Each auto section is a small, error-tolerant function: if one fails it prints "no detectado" and the rest continues.

| | Before (v2) | Now (v3) |
| :--- | :--- | :--- |
| Format | single file, 300 lines | main (<= 350) + annex (<= 700) linked from the main |
| Front matter | project, path, repo, owner_bot, branch, commit, generated_at, generator_version | + `last_commit_date`, `files_total`, `map_format: 3`, `annex`, `generator_version: 3.2` |
| Routes | none | `METHOD route -> file` for Next (app/pages/api), Astro, SvelteKit, Nuxt, Django (`urls.py`, 1st-level includes), FastAPI/Flask/Express/Nest, React Router, TanStack Router |
| Database | migration count, model names | tables with columns, types and `FK->` from SQL migrations, Prisma, Django models, SQLAlchemy |
| External services | none | table `service -> evidence` from dependencies and env var **names** |
| Key files | none | entrypoints/configs/biggest modules with a one-line purpose (docstring / first comment / folder README) |
| Run & test | npm scripts, make targets | + test commands, how to start (dev/docker compose/`dev-env.sh`), ports |
| Deploy | agent-written only | + auto pipeline: GitHub workflows, `vercel.json` crons, `render.yaml`, Docker, CDK, wrangler, Supabase |
| Hot spots | none | last commit date, 15 recent commits (no authors), top files/dirs in 90 days, active remote branches |
| Stats | none | files/lines per language, 10 biggest files ("do not read whole") |
| Agent sections | Purpose, Responsibilities, Deploy, Conventions, Pitfalls, Owner | + Data flow, Glossary, "Where to change X" recipes, Related maps, Risks / do-not-touch |
| Regeneration | replaces auto blocks | same, plus section-level merge: v2 maps get the new sections appended with `TODO(agent)`, nothing filled is lost |
| Checks | `--check-stale` | + `--list-todo`, `--check-diagrams` |

Auto blocks are wrapped in `<!-- auto:start X -->` / `<!-- auto:end X -->`; agent sections carry `<!-- TODO(agent) -->` until filled (skill `fill_context_map`). If an auto section overflows its share of the main map it is summarised and the rest goes to the annex.

### Project structure: annotated tree (v3.2)
The old folder topology only listed first-level names (no purpose), so it was dropped when the architecture diagrams arrived. It is back, **annotated**: the map now says which folders and files exist **and what each is for**, so an agent goes straight to the right place without reading everything.

| | Before | Now |
| :--- | :--- | :--- |
| Folder topology (v3.0/3.1) | first-level names + file counts, no purpose, removed | **`Estructura del proyecto`** (`auto:structure`): `text` tree, 2-3 levels, key files (entrypoints, configs, routers, models, READMEs), every line ends in `  # <purpose>` or `  # TODO(agent)` |
| Deep tree | none | annex `Estructura del proyecto (árbol profundo)`: up to 4 levels, more key files, same purposes |
| Noise | all listed | `node_modules`, `.next`, `dist`, `build`, `vendor`, `coverage`, `__pycache__`, `.venv` ignored; `migrations/ (N archivos)` and big folders collapsed (`… (+N archivos)`); respects `.gitignore` |
| Purposes on regeneration | n/a | **kept by relative path**; new paths get `# TODO(agent)`; vanished paths are dropped |
| Auto purpose | n/a | only with evidence: folder README first line, `package.json` `description`, module docstring (`__init__.py`/`main.py`/`app.py`), or a known convention (`tests/` -> "pruebas", `migrations/` -> "migraciones de BD"). Never invented |
| Mermaid | none | optional `auto:structure-diagram`: `flowchart TB` of 1st/2nd-level folders **with** a purpose, <= ~20 nodes, omitted if it adds nothing or does not fit |

```text
portal/
├── agency/  # modelos, vistas y tareas de campañas y creadores
│   ├── models.py  # modelos de campañas, pagos y creadores
│   └── migrations/ (92 archivos)  # migraciones de BD
├── ai_gateway/  # TODO(agent)
└── manage.py  # CLI de administración Django
```
The text tree is the primary artifact (an agent reads it as is); the Mermaid is a visual complement and is the first thing dropped when the 350-line budget is tight. The agent fills each `# TODO(agent)` with 3-8 words taken from README/configs/entrypoints (skill `fill_context_map`, step 4b); `--list-todo` lists what is left, `--check-stale` flags drift (new / gone paths). Regenerating inherits the purposes into the annex tree.

**Why 350 (was 300):** the tree needs ~50-70 lines and must not be cut. The extra 50 lines go to it; the lists that used to grow with the budget (routes, files index, hot spots, stats) keep their 300-line size, and their long versions (full routes, top-40 index, long commit lists, full ER) live in the annex.

### Diagrams (v3.1) and validation
Every map now carries useful diagrams with **real names taken from the code**, in valid Mermaid:

| | Before (v3.0) | Now (v3.1) |
| :--- | :--- | :--- |
| Folder diagram (`auto:diagram`) | `graph TD` of top-level folders (little use; the text list already exists) | **removed** (migration deletes it); replaced in v3.2 by the annotated tree above |
| Database | tables as text only | **auto `erDiagram`** (`auto:er`): ~18 most-connected entities, <= 6 key columns, FK / one-to-one / M2M relations; the full one (~60 entities) in the annex. Ids sanitised (`agency.Campaign` -> `agency_Campaign`). Omitted if the project has no DB |
| Deployment | text list | + **auto `flowchart`** (`auto:deploy-diagram`): GitHub workflows -> Vercel / Render / AWS (Fargate) / Docker / Cloudflare / Lovable..., <= 12 nodes, only detected pieces (omitted if none) |
| Architecture / data flow | optional mermaid hidden in the text section (10 of 28 maps) | **mandatory** section `Diagrama de arquitectura / flujo de datos` (`TODO(agent)`): `flowchart` with clients, app/modules, APIs, services, DBs, queues/cron, external integrations and auth (<= ~25 nodes) |
| Sequence | none | **mandatory** section `Diagramas de secuencia` (`TODO(agent)`): 1-2 `sequenceDiagram` of real flows (login, main request, job, payment, webhook) or one line `N/A: <reason>` |
| Validation | none | `scripts/validate_mermaid.py` (real `mmdc`, or light fallback) |

Migration (idempotent, on regeneration): the old `auto:diagram` section is dropped, new sections are added (with `TODO(agent)` where an agent must draw), a single trivial mermaid inside the old "Flujo de datos" section is moved to its new section, everything filled is kept. `--list-todo` also reports a map whose mandatory flowchart / sequence is missing or empty.

**Validate** (`python3 scripts/validate_mermaid.py MAP.md [--light] [--json]`, also checks `MAP.anexo.md`; exit 0 all valid, 1 invalid blocks, 2 error):
1. Real validator: `mmdc` (mermaid-cli) found via `$MMDC`, `~/.local/share/context-forge-mmdc/node_modules/.bin/mmdc`, or `PATH`. All blocks render in one run (~1-2 s); on failure it bisects and reports block number, line, type and error.
2. Fallback (no node) or `--light`: first keyword, balanced brackets/quotes, legal node ids, `erDiagram` entity/relationship syntax and known types, `sequenceDiagram` participants/arrows. Stricter on ER types, less complete than `mmdc`. The report states which validator ran.

Install the real validator once (idempotent; uses your system Google Chrome, no Chromium download):
```bash
bash scripts/setup_mermaid_validator.sh   # -> ~/.local/share/context-forge-mmdc (needs node + npm)
```
Annex cap raised from 500 to **700** lines because the full ER (~300 lines) lives there; the ER block is never truncated (a cut diagram would be invalid). To make room in the main map (<= 350) the generator shrinks other auto lists (hot spots, routes, DB text...) and keeps the ER at >= ~48 lines.

### Batch
```bash
cp projects.example.tsv projects.tsv     # name<TAB>path<TAB>owner_bot<TAB>notes ; '#' = comment
python3 scripts/generate_context_map.py --batch projects.tsv --out-dir "$CONTEXT_MAPS_DIR"
```

### Flow
1. `read_architecture_map`: look in `$CONTEXT_MAPS_DIR/<project>.md`, then repo `context-map.md`; run `--check-stale`; if stale, use it but verify only changed zones.
2. `fill_context_map`: a CLI fills the `TODO(agent)` sections reading only README, configs and entrypoints.
3. `update_context_map`: **mandatory at the end of every code job**: `--check-stale`, regenerate auto sections, hand-edit only affected sections, copy to the shared dir, keep main <= 350 lines (annex <= 700), redraw + validate affected diagrams, write "mapa actualizado" in the job report.

### Install skills (symlinks)
```bash
bash scripts/install_skills.sh --dry-run   # ~/.cursor, ~/.claude, ~/.agents, ~/.gemini/antigravity
bash scripts/install_skills.sh             # existing real folders are skipped, never overwritten
```
Tests: `python3 -m unittest -v`.

---

## 8. Git Pre-Commit Hook Setup 🔗

The hook only **warns** (missing/stale map via `--check-stale`); it never runs `git add` and always exits 0. It finds the generator through `CONTEXT_FORGE_HOME` (or its own real path if symlinked):
```bash
ln -s "$CONTEXT_FORGE_HOME/hooks/pre-commit-context-check.sh" .git/hooks/pre-commit
```

---

## 9. License 📄

MIT License - Open Source for developers and AI Agents worldwide.
