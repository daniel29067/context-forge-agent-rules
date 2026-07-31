#!/usr/bin/env python3
"""
generate_context_map.py - Automatic Context Map Generator for AI Agents

Scans a repository tree, ignores dependency/build directories, extracts top-level topology,
detects key tech stack configurations, and generates a clean context-map.md file.
"""

import os
import sys
from pathlib import Path

# Directories to ignore automatically during scan
DEFAULT_IGNORED_DIRS = {
    ".git", ".svn", ".hg", "node_modules", ".venv", "venv", "env",
    ".next", ".nuxt", "__pycache__", ".pytest_cache", ".mypy_cache",
    "dist", "build", "out", ".target", "target", ".cache", ".idea",
    ".vscode", ".ds_store", "coverage", ".turbo", ".vercel"
}

# Key configuration files to detect tech stack
CONFIG_MARKERS = {
    "package.json": "Node.js / JavaScript / TypeScript Project",
    "tsconfig.json": "TypeScript",
    "pyproject.toml": "Python (pyproject)",
    "requirements.txt": "Python (pip)",
    "Pipfile": "Python (Pipenv)",
    "go.mod": "Go",
    "Cargo.toml": "Rust",
    "pom.xml": "Java (Maven)",
    "build.gradle": "Java/Kotlin (Gradle)",
    "Docker-compose.yml": "Docker Compose",
    "docker-compose.yaml": "Docker Compose",
    "Dockerfile": "Docker Container",
    "next.config.js": "Next.js",
    "next.config.mjs": "Next.js",
    "vite.config.js": "Vite",
    "vite.config.ts": "Vite",
    "tailwind.config.js": "TailwindCSS",
}

def scan_directory_topology(root_path: Path, max_depth: int = 3) -> str:
    """Generates an ASCII tree representing the project topology."""
    lines = [f"{root_path.name}/"]
    
    def _scan(current_dir: Path, prefix: str = "", depth: int = 1):
        if depth > max_depth:
            return
        
        try:
            entries = sorted(list(current_dir.iterdir()), key=lambda x: (not x.is_dir(), x.name.lower()))
        except PermissionError:
            return
            
        entries = [e for e in entries if e.name not in DEFAULT_IGNORED_DIRS and not e.name.startswith(".")]
        
        for idx, entry in enumerate(entries):
            is_last = (idx == len(entries) - 1)
            connector = "└── " if is_last else "├── "
            child_prefix = "    " if is_last else "│   "
            
            if entry.is_dir():
                lines.append(f"{prefix}{connector}{entry.name}/")
                _scan(entry, prefix + child_prefix, depth + 1)
            else:
                lines.append(f"{prefix}{connector}{entry.name}")
                
    _scan(root_path)
    return "\n".join(lines)

def detect_tech_stack(root_path: Path) -> list:
    """Detects primary technologies based on config markers in the root directory."""
    stack = []
    for file_name, tech in CONFIG_MARKERS.items():
        if (root_path / file_name).exists():
            stack.append(f"- **{tech}** (`{file_name}` detected)")
    return stack if stack else ["- Standard / Unspecified Stack"]

def generate_mermaid_diagram(root_name: str, top_dirs: list) -> str:
    """Generates a Mermaid.js architectural topology diagram for the target repository."""
    if not top_dirs:
        return "```mermaid\ngraph TD\n    Root[\"" + root_name + "\"]\n```"
    
    nodes = []
    links = []
    clean_root = root_name.replace("-", "_").replace(".", "_")
    nodes.append(f'    Root["📦 {root_name} Root"]')
    
    for idx, d in enumerate(top_dirs):
        node_id = f"Domain_{idx}_{d.replace('-', '_').replace('.', '_')}"
        nodes.append(f'    {node_id}["🛡️ /{d}"]')
        links.append(f'    Root --> {node_id}')
        
    diagram = "```mermaid\ngraph TD\n" + "\n".join(nodes) + "\n\n" + "\n".join(links) + "\n```"
    return diagram

def generate_context_map(root_path: Path, output_file: Path):
    """Builds the complete markdown context map."""
    topology = scan_directory_topology(root_path)
    tech_stack = detect_tech_stack(root_path)
    
    # Collect top-level directories for bounded contexts
    top_dirs = sorted([d.name for d in root_path.iterdir() if d.is_dir() and d.name not in DEFAULT_IGNORED_DIRS and not d.name.startswith(".")])
    mermaid_diagram = generate_mermaid_diagram(root_path.name, top_dirs)
    
    contexts_markdown = []
    for d_name in top_dirs:
        readme_path = root_path / d_name / "README.md"
        has_readme = " (Includes local README.md)" if readme_path.exists() else ""
        contexts_markdown.append(f"### Domain: `/{d_name}`{has_readme}\n- **Path**: `{d_name}/`\n- **Responsibility**: [Define primary responsibility for {d_name}]\n")

    content = f"""# Project Context Map: {root_path.name}

> **Notice for AI Agents**: This is an automatically generated Context Map representing the static topology of this codebase. Consult this map **BEFORE** reading or editing source files.

---

## 1. Tech Stack & Signals

{chr(10).join(tech_stack)}

---

## 2. High-Level Folder Topology

```text
{topology}
```

---

## 3. Visual Architectural Diagram (Target Project)

{mermaid_diagram}

---

## 4. Bounded Contexts & Domain Boundaries

{chr(10).join(contexts_markdown) if contexts_markdown else "*No top-level domain subdirectories detected.*"}

---

## 5. Agent Execution Guidelines
1. **Read Map First**: Identify the directory associated with your task.
2. **Scan Domain**: Zoom into `<domain>/` and check for local `README.md` or exported types.
3. **Trace Dependencies**: Trace imports before modifying shared models across domain boundaries.
4. **Token Diet**: Do NOT load unneeded files into the LLM context window.
"""

    output_file.write_text(content, encoding="utf-8")
    print(f"✅ Successfully generated Context Map with Mermaid Diagram at: {output_file.resolve()}")


def main():
    target_dir = Path.cwd()
    if len(sys.argv) > 1:
        target_dir = Path(sys.argv[1]).resolve()
        
    output_path = target_dir / "context-map.md"
    generate_context_map(target_dir, output_path)

if __name__ == "__main__":
    main()
