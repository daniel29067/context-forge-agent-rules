# Domain Context: [Domain Name]

> **Notice for AI Agents**: This README defines the local boundaries, exported interfaces, and file responsibilities for the `[directory_path]` bounded context.

---

## 1. Domain Responsibility
[Describe what this specific subdirectory does and what functionality it owns]

---

## 2. Directory Structure & Key Files

```text
[subdirectory-path]/
├── models.py            # Local domain entity definitions
├── router.py            # Local HTTP routes
├── service.py           # Domain business logic
└── README.md            # Local domain context (this file)
```

---

## 3. Exported Interfaces & Contracts
- **Types / Models**: `[e.g., User, UserCreateDTO, AuthState]`
- **Public Functions**: `[e.g., authenticate_user(), create_session()]`
- **Events / Endpoints**: `[e.g., POST /api/v1/auth/login]`

---

## 4. Internal & External Dependencies
- **Depends On**: `[e.g., /backend/db/ (Database Connection)]`
- **Consumed By**: `[e.g., /frontend/src/features/auth/]`

---

## 5. Local Coding Conventions
- [Convention 1: e.g., All async database calls must use async sessions]
- [Convention 2: e.g., Throw custom DomainException for business errors]
