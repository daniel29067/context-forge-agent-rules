# Project Context Map: [Project Name]

> **Notice for AI Agents**: This is the static architectural skeleton of the project. Use this map to locate files and understand domain boundaries **BEFORE** attempting to read source code. Do NOT edit code based solely on this file.

---

## 1. Executive Summary & Tech Stack

- **Project Purpose**: [Brief 1-2 sentence description of the project]
- **Primary Frameworks**: [e.g., Next.js 14, FastAPI, PostgreSQL, Supabase]
- **State & Data Stores**: [e.g., Zustand, Redis, Prisma]
- **Key External Services**: [e.g., Stripe, OpenAI API, Databricks]

---

## 2. High-Level Folder Topology

```text
[project-root]/
├── frontend/                 # Bounded Context: Next.js UI & Client State
├── backend/                  # Bounded Context: Python FastAPI & DB Services
│   ├── api/                  # REST Endpoint routes
│   ├── db/                   # Database models, Alembic migrations
│   └── services/             # Core business logic
├── shared/                   # Shared types, DTOs, and schemas
└── docs/                     # Project documentation & specs
```

---

## 3. Bounded Contexts & Responsibilities

### Domain A: Frontend (`/frontend`)
- **Responsibility**: User Interface, client-side routing, view state management.
- **Entry Points**: `src/app/page.tsx`, `src/components/`
- **Isolation Rules**: Must never import raw database logic or server secrets.

### Domain B: Backend (`/backend`)
- **Responsibility**: API authentication, business rules, persistence.
- **Entry Points**: `main.py`, `api/v1/router.py`
- **Isolation Rules**: Independent of UI presentation logic. Communicates via JSON DTOs.

---

## 4. Key Data Flows & Architectural Boundaries

```mermaid
graph TD
    Client["Frontend (Next.js)"] -->|"HTTPS / REST"| API["Backend API (FastAPI)"]
    API -->|"ORM Queries"| DB[(Database)]
    API -->|"Async Jobs"| Queue["Task Queue / Worker"]
```

---

## 5. Agent Navigation Rules
1. **Targeted Retrieval**: Locate the directory responsible for your target feature in Section 2 & 3.
2. **Domain Zoom**: Run `scan_domain_context("<subdirectory>")` on that subfolder.
3. **Trace Imports**: If changing shared entities in `/shared`, run `trace_dependencies` before editing downstream consumers.
