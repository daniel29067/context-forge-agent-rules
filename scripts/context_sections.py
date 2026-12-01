"""
context_sections.py - Secciones automaticas de los mapas de contexto v3 (solo stdlib).

Cada seccion es una funcion pequena `sec_X(ctx, lim) -> (lineas_principal, lineas_anexo)` (o None para omitirla).
`safe()` las envuelve: si una falla escribe "no detectado" y el generador sigue.
Solo se extraen METADATOS (nombres, rutas, tipos). Nunca se copia codigo fuente ni valores de secretos.
Lectura de contenido: tope de tamano y lista negra (.env*, *.pem, *.key, service-account*, .secrets/, credenciales).
"""

import fnmatch
import json
import os
import re
import subprocess
import time
from collections import Counter
from pathlib import Path

IGNORED_DIRS = {
    ".git", ".svn", ".hg", "node_modules", ".venv", "venv", "env",
    ".next", ".nuxt", "__pycache__", ".pytest_cache", ".mypy_cache",
    "dist", "build", "out", ".target", "target", ".cache", ".idea",
    ".vscode", "coverage", ".turbo", ".vercel", ".svelte-kit", ".astro",
}

# patron (minusculas, fnmatch) -> tecnologia
PATTERNS = [
    ("manage.py", "Django"), ("astro.config.*", "Astro"), ("svelte.config.*", "SvelteKit"),
    ("nuxt.config.*", "Nuxt"), ("vite.config.*", "Vite"), ("next.config.*", "Next.js"),
    ("tailwind.config.*", "Tailwind CSS"), ("vercel.json", "Vercel"), ("render.yaml", "Render"),
    ("wrangler.toml", "Cloudflare Wrangler"), ("wrangler.json*", "Cloudflare Wrangler"),
    ("dockerfile*", "Docker"), ("docker-compose*.y*ml", "Docker Compose"),
    ("compose.y*ml", "Docker Compose"), ("databricks.yml", "Databricks"),
    ("package.swift", "Swift Package"), ("*.xcodeproj", "Xcode"), ("*.xcworkspace", "Xcode"),
    ("playwright.config.*", "Playwright"), ("vitest.config.*", "Vitest"),
    ("jest.config.*", "Jest"), ("pytest.ini", "pytest"), ("conftest.py", "pytest"),
    ("tsconfig.json", "TypeScript"), ("package.json", "Node.js"),
    ("pyproject.toml", "Python (pyproject)"), ("requirements*.txt", "Python (pip)"),
    ("pipfile", "Python (Pipenv)"), ("go.mod", "Go"), ("cargo.toml", "Rust"),
    ("pom.xml", "Java (Maven)"), ("build.gradle*", "Gradle"), ("makefile", "Make"),
]
DEPS = {
    "next": "Next.js", "astro": "Astro", "@sveltejs/kit": "SvelteKit", "nuxt": "Nuxt",
    "vite": "Vite", "tailwindcss": "Tailwind CSS", "prisma": "Prisma", "@prisma/client": "Prisma",
    "lovable-tagger": "Lovable", "@playwright/test": "Playwright", "vitest": "Vitest",
    "jest": "Jest", "react": "React", "vue": "Vue", "svelte": "Svelte",
    "@supabase/supabase-js": "Supabase", "@tanstack/react-router": "TanStack Router",
    "react-router-dom": "React Router", "react-router": "React Router", "express": "Express",
}
CONFIG_GLOBS = [p for p, _ in PATTERNS] + [
    ".env.example", ".env.sample", ".env.template", "schema.prisma", "config.toml", "*.config.*",
]
ENV_FILES = (".env.example", ".env.sample", ".env.template")  # NUNCA .env
DENY_RE = re.compile(r"(^|/)(\.env(?!\.(example|sample|template)$)[^/]*|\.secrets?(/|$)|service-account[^/]*|"
                     r"[^/]*credentials[^/]*\.json|id_rsa[^/]*|[^/]*\.(pem|key|p12|pfx|jks|keystore))$|(^|/)\.secrets?/", re.I)
HTTP = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "ANY")
SECRET_RE = re.compile(
    r"(?i)\b(secret|passw(or)?d|passwd|token|api[_-]?key|private[_-]?key)\b\s*[:=]\s*\S+|BEGIN [A-Z ]*KEY|"
    r"sk_(live|test)_|AKIA[0-9A-Z]{8,}|ghp_[A-Za-z0-9]{10,}|xox[bap]-|[A-Za-z0-9+/=_-]{32,}")


# ---------------------------------------------------------------- utilidades
def run_git(root, *args, cap=None):
    """Salida de git en root, o None si falla."""
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, errors="ignore")
    except OSError:
        return None
    return (r.stdout[:cap] if cap else r.stdout).strip() if r.returncode == 0 else None


def read_text(path, cap=200_000):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read(cap)
    except OSError:
        return ""


def list_files(root):
    """Rutas relativas (posix). git ls-files (respeta .gitignore) o recorrido con fallback."""
    out = None
    if run_git(root, "rev-parse", "--is-inside-work-tree") == "true":
        try:
            r = subprocess.run(
                ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                capture_output=True, text=True, errors="ignore")
            if r.returncode == 0:
                out = [p for p in r.stdout.split("\0") if p and (root / p).exists()]
        except OSError:
            pass
    if out is None:
        out = []
        for dp, dns, fns in os.walk(root):
            dns[:] = [d for d in dns if d not in IGNORED_DIRS]
            rel = Path(dp).relative_to(root)
            out += [(rel / f).as_posix() for f in fns]
    return [p for p in out if not any(c in IGNORED_DIRS or c.startswith(".") for c in p.split("/"))]


def build_tree(files):
    tree = {}
    for p in files:
        node = tree
        parts = p.split("/")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = None
    return tree


def count(node):
    return sum(1 if v is None else count(v) for v in node.values())


def top_dirs(tree):
    return sorted(k for k, v in tree.items() if isinstance(v, dict))


def child(tree, prefix):
    return tree if not prefix else tree.get(prefix, {})


def wrap(items, width=112, sep=" · "):
    lines, cur = [], ""
    for it in items:
        if cur and len(cur) + len(sep) + len(it) > width:
            lines.append(cur)
            cur = it
        else:
            cur = cur + sep + it if cur else it
    return lines + ([cur] if cur else [])


def norm(name):
    return name.lower().replace("_", "-").replace(".", "-")


def looks_secret(s):
    return bool(SECRET_RE.search(s))


def clean_purpose(s, n=90):
    s = re.sub(r"\s+", " ", s.replace("`", "'").replace("|", "/")).strip(" #*/-—:\"'")
    return "" if not s or looks_secret(s) else (s[:n - 1] + "…" if len(s) > n else s)


def call_args(text, start, cap=800):
    """Argumentos (separados por comas de nivel 0) de la llamada cuyo '(' esta justo antes de `start`."""
    args, cur, depth, quote, i = [], [], 1, None, start
    end = min(len(text), start + cap)
    while i < end:
        c = text[i]
        if quote:
            cur.append(c)
            if c == "\\" and i + 1 < end:
                cur.append(text[i + 1])
                i += 1
            elif c == quote:
                quote = None
        elif c in "'\"":
            quote = c
            cur.append(c)
        elif c in "([{":
            depth += 1
            cur.append(c)
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                args.append("".join(cur).strip())
                return args
            cur.append(c)
        elif c == "," and depth == 1:
            args.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    return None  # no cerro dentro del tope


def split_top(text):
    """Divide `text` por comas de nivel 0 (reusa call_args)."""
    return call_args(text + ")", 0, cap=len(text) + 2) or []


# ---------------------------------------------------------------- contexto
class Ctx:
    def __init__(self, root, name, max_lines=350, annex=None, budget_s=45):
        self.root, self.name, self.max_lines, self.annex = Path(root), name, max_lines, annex
        self.files = list_files(self.root)
        self.fileset = set(self.files)
        self.tree = build_tree(self.files)
        self.git = run_git(self.root, "rev-parse", "--is-inside-work-tree") == "true"
        self.scale, self.topo_budget, self.related = 1.0, 40, []
        self.tree_lines, self.annex_tree, self.purposes = 70, 120, {}  # tope del arbol (principal / anexo); propositos conservados {ruta: texto}
        self._t0, self._budget, self._memo, self._size = time.time(), budget_s, {}, {}

    def lim(self, n):
        return max(3, int(n * self.scale * min(1, self.max_lines / 300)))  # las listas no crecen con 350: ese espacio es del arbol

    def more(self, n):
        return f"… (+{n}; completo en el anexo)" if self.annex else f"… (+{n} más)"

    def late(self):
        return time.time() - self._t0 > self._budget

    def memo(self, key, fn):
        if key not in self._memo:
            try:
                self._memo[key] = fn(self)
            except Exception:  # una deteccion rota no debe tumbar a las demas
                self._memo[key] = None
        return self._memo[key]

    def read(self, rel, cap=200_000):
        if DENY_RE.search(rel) or self.late():
            return ""
        return read_text(self.root / rel, cap)

    def size(self, rel):
        if rel not in self._size:
            try:
                self._size[rel] = (self.root / rel).stat().st_size
            except OSError:
                self._size[rel] = 0
        return self._size[rel]

    def named(self, *globs):
        """Archivos cuyo nombre (minusculas) coincide con algun glob."""
        return [f for f in self.files if any(fnmatch.fnmatch(f.rsplit("/", 1)[-1].lower(), g) for g in globs)]

    def pkgs(self):
        return self.memo("pkgs", _pkgs) or []

    def deps(self):
        """{nombre normalizado: 'archivo: nombre'} de package.json, requirements, pyproject, Pipfile, go.mod."""
        return self.memo("deps", _deps) or {}

    def has_dep(self, *names):
        d = self.deps()
        return any(fnmatch.fnmatch(k, norm(n)) for n in names for k in d)

    def env_names(self):
        return self.memo("env", _env_names) or []


def _pkgs(ctx):
    out = []
    for f in ctx.named("package.json")[:60]:
        try:
            d = json.loads(ctx.read(f))
        except ValueError:
            continue
        if isinstance(d, dict):
            deps = {**(d.get("dependencies") or {}), **(d.get("devDependencies") or {})}
            out.append((os.path.dirname(f), deps if isinstance(deps, dict) else {},
                        d.get("scripts") if isinstance(d.get("scripts"), dict) else {}, f))
    return out


def _deps(ctx):
    out = {}
    for _, deps, _, f in ctx.pkgs():
        for n in deps:
            out.setdefault(norm(n), f"{f}: {n}")
    py = ctx.named("requirements*.txt", "pyproject.toml", "pipfile", "setup.py", "go.mod")
    py += [f for f in ctx.files if "/requirements/" in "/" + f and f.endswith(".txt") and f not in py]
    for f in py[:40]:
        text, base = ctx.read(f), f.rsplit("/", 1)[-1].lower()
        names = []
        if base == "go.mod":
            names = re.findall(r"^\s*(?:require\s+)?([\w.\-]+\.[\w.\-]+/[\w.\-/]+)\s+v\d", text, re.M)
        elif base == "pyproject.toml":
            for blk in re.findall(r"dependencies[\w\-.\"]*\s*=\s*\[(.*?)\]", text, re.S):
                names += re.findall(r"[\"']([A-Za-z0-9_.\-]+)", blk)
            for blk in re.findall(r"^\[tool\.poetry[^\]]*dependencies[^\]]*\]\n(.*?)(?=^\[|\Z)", text, re.M | re.S):
                names += re.findall(r"^([A-Za-z0-9_.\-]+)\s*=", blk, re.M)
        elif base == "pipfile":
            for blk in re.findall(r"^\[(?:dev-)?packages\]\n(.*?)(?=^\[|\Z)", text, re.M | re.S):
                names += re.findall(r"^([A-Za-z0-9_.\-]+)\s*=", blk, re.M)
        elif base == "setup.py":
            names = re.findall(r"[\"']([A-Za-z0-9_.\-]+)\s*(?:[<>=!~]|[\"'])", text)
        else:
            names = re.findall(r"^\s*([A-Za-z0-9][A-Za-z0-9_.\-]*)", text, re.M)
        for n in names:
            out.setdefault(norm(n), f"{f}: {n}")
    return out


def _env_names(ctx):
    """[(NOMBRE, archivo)] solo de .env.example/.sample/.template (raiz y hasta 2 niveles). Nunca valores."""
    dirs = [""]
    for d1, n1 in ctx.tree.items():
        if isinstance(n1, dict):
            dirs.append(d1)
            dirs += [f"{d1}/{d2}" for d2, n2 in n1.items() if isinstance(n2, dict)]
    out, seen = [], set()
    for d in dirs:
        for f in ENV_FILES:
            p = ctx.root / d / f
            if p.is_file():
                rel = f"{d}/{f}".lstrip("/")
                for n in re.findall(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", read_text(p), re.M):
                    if n not in seen:
                        seen.add(n)
                        out.append((n, rel))
    return out


def safe(fn, ctx, lim=None):
    """Ejecuta una seccion; si falla devuelve 'no detectado' (nunca aborta). None = omitir seccion."""
    try:
        r = fn(ctx)
    except Exception as e:  # noqa: BLE001
        return ([f"_no detectado ({type(e).__name__})_"], [])
    if r is None:
        return None
    m, a = r
    return (m or ["_no detectado_"], a or [])


def is_empty(res):
    return bool(res) and len(res[0]) == 1 and res[0][0].startswith(("_No ", "_no "))


# ---------------------------------------------------------------- stack / dominios / comandos / env (v2)
def detect_dir(ctx, node, prefix):
    found, base = {}, f"{prefix}/" if prefix else ""
    for name in node:
        low = name.lower()
        for pat, tech in PATTERNS:
            if fnmatch.fnmatch(low, pat):
                found.setdefault(tech, f"{base}{name}")
    if isinstance(node.get("supabase"), dict) and {"migrations", "functions", "config.toml"} & set(node["supabase"]):
        found.setdefault("Supabase", f"{base}supabase/")
    if isinstance(node.get("prisma"), dict) and "schema.prisma" in node["prisma"]:
        found.setdefault("Prisma", f"{base}prisma/schema.prisma")
    if "package.json" in node:
        try:
            pkg = json.loads(ctx.read(f"{base}package.json"))
            deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
            for dep, tech in DEPS.items():
                if dep in deps:
                    found.setdefault(tech, f"{base}package.json: {dep}")
        except (ValueError, AttributeError):
            pass
    if "manage.py" in node and "Django" in found:
        st = [f"{d}/settings.py" for d, n in node.items() if isinstance(n, dict) and "settings.py" in n]
        if st:
            found["Django"] += f" (settings: {st[0]})"
    for f in ("pyproject.toml", "requirements.txt"):
        if f in node and "pytest" in ctx.read(f"{base}{f}").lower():
            found.setdefault("pytest", f"{base}{f}")
    return list(found.items())


def sec_stack(ctx):
    lines = [f"- **{t}** (`{e}`)" for t, e in detect_dir(ctx, ctx.tree, "")]
    for d in top_dirs(ctx.tree)[:25]:
        det = detect_dir(ctx, ctx.tree[d], d)
        if det:
            lines.append(f"- `{d}/`: " + ", ".join(t for t, _ in det))
    lim = ctx.lim(16)
    if len(lines) > lim:
        lines = lines[:lim - 1] + [ctx.more(len(lines) - lim + 1)]
    return lines or ["_No se detectó stack._"], []


def sec_domains(ctx):
    ds = top_dirs(ctx.tree)
    items = [f"`{d}/` ({count(ctx.tree[d])}{' · README' if 'README.md' in ctx.tree[d] else ''})" for d in ds[:40]]
    lines = ["Carpetas de primer nivel (n.º de archivos):"] + wrap(items) if items else []
    if len(ds) > 40:
        lines.append(f"… (+{len(ds) - 40} carpetas más)")
    return lines or ["_Sin subcarpetas de primer nivel._"], []


def sec_commands(ctx):
    lines = []
    for prefix in [""] + top_dirs(ctx.tree)[:25]:
        node, where = child(ctx.tree, prefix), (f"`{prefix}/` " if prefix else "")
        if "package.json" in node:
            try:
                scripts = list(json.loads(ctx.read(f"{prefix}/package.json".lstrip("/"))).get("scripts", {}))
            except (ValueError, AttributeError):
                scripts = []
            if scripts:
                lines.append(f"- {where}npm run: " + " · ".join(scripts[:12]))
        if "Makefile" in node:
            targets = re.findall(r"^([A-Za-z0-9_][A-Za-z0-9_.-]*)\s*:(?!=)", ctx.read(f"{prefix}/Makefile".lstrip("/")), re.M)
            if targets:
                lines.append(f"- {where}make: " + " · ".join(dict.fromkeys(targets))[:150])
        if "manage.py" in node:
            lines.append(f"- {where}`python manage.py runserver | migrate | test`")
    lim = ctx.lim(10)
    if len(lines) > lim:
        lines = lines[:lim - 1] + [ctx.more(len(lines) - lim + 1)]
    return lines or ["_No se detectaron comandos._"], []


def sec_env(ctx):
    """SOLO nombres. Principal: hasta 40 nombres; anexo: todos."""
    names = ctx.env_names()
    if not names:
        return ["_No hay .env.example/.sample/.template (los .env reales nunca se leen)._"], []
    srcs = list(dict.fromkeys(s for _, s in names))
    head = f"Fuente: {', '.join(f'`{s}`' for s in srcs[:6])}{' …' if len(srcs) > 6 else ''} (solo nombres; {len(names)} variables)"
    n = ctx.lim(40)
    body = "`" + "`, `".join(x for x, _ in names[:n]) + "`" + (f" … (+{len(names) - n}; completo en el anexo)" if len(names) > n and ctx.annex else
                                                                  f" … (+{len(names) - n} más)" if len(names) > n else "")
    annex = []
    if len(names) > n:
        annex = wrap([f"`{x}`" for x, _ in names], 112, ", ")[:60]
    return [head, "", body], annex


# ---------------------------------------------------------------- A. rutas
def fs_route(rest):
    segs = [s for s in rest.split("/") if s and not (s.startswith("(") and s.endswith(")")) and not s.startswith("@")]
    if segs and segs[-1] == "index":
        segs.pop()
    return "/" + "/".join(segs)


def exported_methods(text):
    ms = set(re.findall(r"export\s+(?:async\s+)?(?:function|const)\s+(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b", text))
    ms |= {m.upper() for m in re.findall(r"req(?:uest)?\.method\s*===?\s*['\"](\w+)['\"]", text)}
    return sorted(ms, key=HTTP.index) or ["ANY"]


def django_urls(text):
    """[(patron, objetivo, nombre, es_include)] de path()/re_path()/url() de un urls.py."""
    out = []
    for m in re.finditer(r"\b(path|re_path|url)\(", text):
        a = call_args(text, m.end())
        if not a or len(a) < 2:
            continue
        lit = re.match(r"^[rbuf]*(['\"])(.*)\1$", a[0], re.S)
        if not lit:
            continue
        pat = re.sub(r"\(\?P<(\w+)>[^)]*\)", r"<\1>", lit.group(2)).lstrip("^").rstrip("$")
        inc = re.match(r"include\(\s*[rbuf]*['\"]([\w.]+)['\"]", a[1])
        nm = re.search(r"\bname\s*=\s*['\"]([^'\"]+)", ", ".join(a[2:]))
        target = inc.group(1) if inc else re.sub(r"\s+", " ", a[1])[:48]
        if not inc and a[1].startswith("include("):
            inc, target = True, "include(...)"
        out.append((pat, target, nm.group(1) if nm else "", bool(inc)))
    return out


def _routes_django(ctx):
    urls = [f for f in ctx.files if f.endswith("/urls.py") or f == "urls.py"]
    if not urls:
        return []
    def resolve(mod):
        p = mod.replace(".", "/")
        for cand in (p + ".py", p + "/__init__.py"):
            hit = [f for f in urls if f == cand or f.endswith("/" + cand)]
            if hit:
                return hit[0]
        return None
    root_mod = None
    for f in ctx.named("settings*.py")[:10]:
        m = re.search(r"ROOT_URLCONF\s*=\s*['\"]([\w.]+)", ctx.read(f))
        if m:
            root_mod = m.group(1)
            break
    root = resolve(root_mod) if root_mod else None
    root = root or min(urls, key=lambda f: (f.count("/"), f))
    out, seen = [], set()

    def emit(f, prefix, depth):
        seen.add(f)
        for pat, target, name, inc in django_urls(ctx.read(f)):
            full = prefix + pat
            f2 = resolve(target) if inc else None
            if inc and f2 and depth == 0 and f2 not in seen:
                emit(f2, full, 1)
            elif inc:
                out.append(("INCLUDE", "/" + full.lstrip("/"), f, f"-> {f2 or target}"))
            else:
                out.append(("ANY", "/" + full.lstrip("/"), f, target + (f", name={name}" if name else "")))
    emit(root, "", 0)
    for f in urls:
        if f not in seen:
            emit(f, "", 1)
    return out


def _routes_fs(ctx):
    out, pk = [], ctx.pkgs()
    def roots(dep_names, cfg):
        r = {d for d, deps, _, _ in pk if any(n in deps for n in dep_names)}
        return r | {os.path.dirname(f) for f in ctx.named(cfg)} if cfg else r
    def under(f, root, sub):
        pre = (root + "/" if root else "") + sub + "/"
        return f[len(pre):] if f.startswith(pre) else None
    nx, ast, sv = roots(("next",), "next.config.*"), roots(("astro",), "astro.config.*"), roots(("@sveltejs/kit",), "svelte.config.*")
    nu, tt = roots(("nuxt",), "nuxt.config.*"), roots(("@tanstack/react-router",), None)
    jsx = r"(?:tsx|jsx|ts|js|mdx)"
    for f in ctx.files:
        for r in nx:
            for sub in ("app", "src/app"):
                rest = under(f, r, sub)
                m = rest and re.match(r"^(?:(.*)/)?(page|route)\.(?:tsx|jsx|ts|js)$", rest)
                if m:
                    route = fs_route(m.group(1) or "")
                    if m.group(2) == "page":
                        out.append(("PAGE", route, f, ""))
                    else:
                        out += [(mt, route, f, "api") for mt in exported_methods(ctx.read(f))]
            for sub in ("pages", "src/pages"):
                rest = under(f, r, sub)
                m = rest and re.match(rf"^(.*)\.{jsx}$", rest)
                if m and not m.group(1).rsplit("/", 1)[-1].startswith("_") and not re.search(r"\.(test|spec)$", m.group(1)):
                    route = fs_route(m.group(1))
                    if m.group(1).startswith("api/"):
                        out += [(mt, route, f, "api") for mt in exported_methods(ctx.read(f))]
                    else:
                        out.append(("PAGE", route, f, ""))
        for r in ast:
            rest = under(f, r, "src/pages")
            m = rest and re.match(r"^(.*)\.(astro|md|mdx|html|ts|js)$", rest)
            if m:
                if m.group(2) in ("ts", "js"):
                    out += [(mt, fs_route(m.group(1)), f, "endpoint") for mt in exported_methods(ctx.read(f))]
                else:
                    out.append(("PAGE", fs_route(m.group(1)), f, ""))
        for r in sv:
            rest = under(f, r, "src/routes")
            m = rest and re.match(r"^(?:(.*)/)?\+(page\.svelte|server\.(?:ts|js))$", rest)
            if m:
                if m.group(2).startswith("page"):
                    out.append(("PAGE", fs_route(m.group(1) or ""), f, ""))
                else:
                    out += [(mt, fs_route(m.group(1) or ""), f, "endpoint") for mt in exported_methods(ctx.read(f))]
        for r in nu:
            for sub in ("pages", "app/pages"):
                rest = under(f, r, sub)
                if rest and rest.endswith(".vue"):
                    out.append(("PAGE", fs_route(rest[:-4]), f, ""))
            rest = under(f, r, "server/api") or under(f, r, "server/routes")
            m = rest and re.match(r"^(.*?)(?:\.(get|post|put|patch|delete))?\.(?:ts|js|mjs)$", rest)
            if m:
                pre = "/api" if f.startswith((r + "/" if r else "") + "server/api/") else ""
                out.append(((m.group(2) or "any").upper().replace("ANY", "ANY"), pre + fs_route(m.group(1)), f, "server"))
        for r in tt:
            for sub in ("src/routes", "app/routes"):
                rest = under(f, r, sub)
                m = rest and re.match(r"^(.*)\.(?:tsx|ts|jsx)$", rest)
                if m and not any(p.startswith(("-", "__root")) for p in m.group(1).split("/")):
                    parts = [p for seg in m.group(1).split("/") for p in seg.replace(".lazy", "").split(".")]
                    parts = [p for p in parts if p and not p.startswith("_") and p != "route"]
                    if parts and parts[-1] == "index":
                        parts.pop()
                    out.append(("PAGE", "/" + "/".join(parts), f, "tanstack"))
    return out


def _routes_code(ctx):
    """Decoradores (FastAPI/Flask), app.get(...) (Express/Fastify/Hono/Nest) y React Router, por regex."""
    out = []
    py_fw = ctx.has_dep("fastapi", "flask", "starlette", "sanic", "bottle")
    js_fw = ctx.has_dep("express", "fastify", "koa", "koa-router", "hono", "@hapi/hapi", "restify", "@nestjs/common")
    rr = ctx.has_dep("react-router", "react-router-dom")
    skip = re.compile(r"(^|/)(tests?|migrations|node_modules|__tests__|e2e)/|\.(test|spec)\.|\.d\.ts$|\.min\.")
    n = 0
    for f in ctx.files:
        if n > 4000 or ctx.late():
            break
        ext = f.rsplit(".", 1)[-1] if "." in f else ""
        if skip.search(f) or ext not in ("py", "js", "ts", "tsx", "jsx", "mjs", "cjs"):
            continue
        if ext == "py" and py_fw:
            n += 1
            t = ctx.read(f)
            pre = re.search(r"(?:APIRouter\([^)]*prefix|Blueprint\([^)]*url_prefix)\s*=\s*['\"]([^'\"]+)", t)
            pre = pre.group(1) if pre else ""
            for recv, mt, route in re.findall(r"@(\w+)\.(get|post|put|delete|patch|head|options)\(\s*(?:path\s*=\s*)?[rf]?['\"]([^'\"]*)", t):
                out.append((mt.upper(), (pre if recv != "app" else "") + route, f, "py"))
            for recv, route, ms in re.findall(r"@(\w+)\.route\(\s*['\"]([^'\"]*)['\"]\s*(?:,[^)]*?methods\s*=\s*\[([^\]]*)\])?", t):
                for mt in (re.findall(r"\w+", ms) or ["GET"]):
                    out.append((mt.upper(), (pre if recv != "app" else "") + route, f, "py"))
        elif ext != "py" and (js_fw or rr):
            n += 1
            t = ctx.read(f)
            if js_fw:
                for mt, route in re.findall(r"\b(?:app|router|server|api|routes?|fastify|\w+[Rr]outer)\.(get|post|put|patch|delete|all)\(\s*['\"`](/[^'\"`]*)", t):
                    out.append((mt.upper().replace("ALL", "ANY"), route, f, "js"))
                ctl = re.search(r"@Controller\(\s*['\"]([^'\"]*)", t)
                if ctl is not None:
                    for mt, route in re.findall(r"@(Get|Post|Put|Patch|Delete)\(\s*['\"]?([^'\")]*)", t):
                        out.append((mt.upper(), "/" + (ctl.group(1) + "/" + route).strip("/"), f, "nest"))
            if rr and re.search(r"<Route\b|createBrowserRouter|createHashRouter|useRoutes|createRoutesFromElements", t):
                paths = re.findall(r"<Route\b[^>]*?\bpath=\s*[\"']([^\"']+)", t) + re.findall(r"\bpath:\s*[\"']([^\"']+)", t)
                out += [("ROUTE", p if p.startswith("/") or p == "*" else "/" + p, f, "react-router") for p in dict.fromkeys(paths)][:200]
    return out


def all_routes(ctx):
    def f(c):
        out = (_routes_django(c) or []) + (_routes_fs(c) or []) + (_routes_code(c) or [])
        return sorted(set(out), key=lambda r: (r[1], HTTP.index(r[0]) if r[0] in HTTP else 9, r[2]))
    return ctx.memo("routes", f) or []


def round_robin(items, key, n):
    groups = {}
    for it in items:
        groups.setdefault(key(it), []).append(it)
    out, queues = [], list(groups.values())
    while queues and len(out) < n:
        nxt = []
        for q in queues:
            out.append(q.pop(0))
            if len(out) >= n:
                break
            if q:
                nxt.append(q)
        queues = nxt
    return out


def route_dom(r):
    p = r[2].split("/")
    return "/".join(p[:2]) if p[0] in ("apps", "packages", "services") and len(p) > 2 else p[0]


def fmt_route(r):
    return f"{r[0]} {r[1]} -> {r[2]}" + (f" ({r[3]})" if r[3] and r[3] not in ("api", "py", "js", "endpoint", "server") else "")


def sec_routes(ctx):
    routes = all_routes(ctx)
    if not routes:
        return ["_No se detectaron rutas (Next/Astro/SvelteKit/Nuxt/Django/FastAPI/Flask/Express/React Router/TanStack)._"], []
    doms = Counter(route_dom(r) for r in routes)
    n = ctx.lim(20)
    head = f"{len(routes)} rutas · por carpeta: " + ", ".join(f"{d} {c}" for d, c in doms.most_common(8))
    pick = sorted(round_robin(routes, route_dom, n), key=lambda r: (route_dom(r), r[1]))
    main = [head[:200]] + ["- " + fmt_route(r) for r in pick]
    if len(routes) > len(pick):
        main.append(ctx.more(len(routes) - len(pick)))
    cap = ctx.lim(150)
    annex = ["- " + fmt_route(r) for r in routes[:cap]]
    if len(routes) > cap:
        annex.append(f"… (+{len(routes) - cap} rutas no listadas)")
    return main, annex


# ---------------------------------------------------------------- B. base de datos
def sql_name(s):
    s = s.replace('"', "")
    return s.split(".", 1)[1] if s.startswith("public.") else s


def parse_sql(ctx, tables):
    files = sorted((f for f in ctx.files if f.endswith(".sql") and ("/migrations/" in "/" + f or f.endswith("schema.sql"))),
                   key=lambda f: (os.path.dirname(f), os.path.basename(f)))[:400]
    for f in files:
        text = re.sub(r"--[^\n]*", "", re.sub(r"/\*.*?\*/", "", ctx.read(f), flags=re.S))
        for st in text.split(";"):
            s = st.strip()
            m = re.match(r"create\s+(?:unlogged\s+|temp(?:orary)?\s+)?table\s+(?:if\s+not\s+exists\s+)?([\w\".]+)\s*\(", s, re.I)
            if m:
                t = tables.setdefault(("sql", sql_name(m.group(1))), {"cols": [], "fks": [], "src": f})
                for d in call_args(s, m.end(), cap=30000) or []:
                    add_sql_def(t, d)
                continue
            m = re.match(r"alter\s+table\s+(?:only\s+)?(?:if\s+exists\s+)?([\w\".]+)\s+(.*)$", s, re.I | re.S)
            if m:
                t = tables.setdefault(("sql", sql_name(m.group(1))), {"cols": [], "fks": [], "src": f})
                for clause in split_top(m.group(2)):
                    c = re.match(r"add\s+(?:column\s+)?(?:if\s+not\s+exists\s+)?(.*)", clause.strip(), re.I | re.S)
                    if c:
                        add_sql_def(t, c.group(1))
                    d = re.match(r"drop\s+column\s+(?:if\s+exists\s+)?\"?(\w+)", clause.strip(), re.I)
                    if d:
                        t["cols"] = [c2 for c2 in t["cols"] if c2[0] != d.group(1)]
                continue
            m = re.match(r"drop\s+table\s+(?:if\s+exists\s+)?(.*)", s, re.I | re.S)
            if m:
                for nm in re.findall(r"[\w\".]+", re.sub(r"\b(cascade|restrict)\b", "", m.group(1), flags=re.I)):
                    tables.pop(("sql", sql_name(nm)), None)


def add_sql_def(t, d):
    d = re.sub(r"\s+", " ", d.strip())
    low = d.lower()
    fk = re.search(r"references\s+([\w\".]+)", d, re.I)
    if re.match(r"(constraint|primary key|unique|foreign key|check|exclude|like|index)\b", low):
        pk = re.match(r"(?:constraint \w+ )?primary key \(([^)]*)\)", low)
        if pk:
            names = [x.strip().strip('"') for x in pk.group(1).split(",")]
            t["cols"] = [(c[0], c[1], c[0] in names or c[2], c[3]) for c in t["cols"]]
        if fk:
            t["fks"].append(sql_name(fk.group(1)))
        return
    m = re.match(r'"?(\w+)"?\s+(.*)', d)
    if not m or m.group(1).lower() in ("constraint", "primary", "unique", "foreign", "check"):
        return
    typ = re.split(r"\b(?:not null|null|default|primary|references|unique|check|generated|collate|constraint)\b", m.group(2), 1, flags=re.I)[0].strip()[:24]
    col = (m.group(1), typ or "?", "primary key" in low, sql_name(fk.group(1)) if fk else "")
    t["cols"] = [c for c in t["cols"] if c[0] != col[0]] + [col]
    if col[3]:
        t["fks"].append(col[3])


def parse_prisma(ctx, tables):
    for f in ctx.named("schema.prisma"):
        text = ctx.read(f)
        names = set(re.findall(r"^\s*model\s+(\w+)", text, re.M))
        for m in re.finditer(r"^\s*model\s+(\w+)\s*\{(.*?)^\s*\}", text, re.M | re.S):
            t = tables.setdefault(("prisma", m.group(1)), {"cols": [], "fks": [], "src": f})
            for line in m.group(2).splitlines():
                p = line.strip().split()
                if len(p) < 2 or p[0].startswith(("//", "@@")):
                    continue
                base = p[1].rstrip("?[]")
                if base in names:
                    if "@relation(" in line and "fields:" in line:
                        t["fks"].append(base)
                        t["cols"].append((p[0], base, False, base))
                    continue
                t["cols"].append((p[0], p[1], "@id" in line, ""))


DJ_TYPES = {"ForeignKey": "fk", "OneToOneField": "o2o", "ManyToManyField": "m2m", "CharField": "char", "TextField": "text",
            "PositiveIntegerField": "posint", "IntegerField": "int", "BigIntegerField": "bigint", "DateTimeField": "datetime",
            "BooleanField": "bool", "DecimalField": "decimal", "FloatField": "float", "UUIDField": "uuid", "JSONField": "json"}


def parse_py_models(ctx, tables):
    sa = ctx.has_dep("sqlalchemy", "flask-sqlalchemy", "sqlmodel")
    for f in ctx.files:
        if not f.endswith(".py") or ctx.late():
            continue
        base, dj = f.rsplit("/", 1)[-1], "/models/" in "/" + f or f.endswith("models.py")
        if not (dj or sa) or "/migrations/" in "/" + f or re.search(r"(^|/)tests?/", f):
            continue
        text = ctx.read(f)
        parts = f.split("/")
        app = parts[-2] if base == "models.py" else (parts[parts.index("models") - 1] if "models" in parts[:-1] and parts.index("models") > 0 else "")
        heads = list(re.finditer(r"^class\s+(\w+)\s*\(([^)]*)\)\s*:", text, re.M))
        for i, m in enumerate(heads):
            body = text[m.end(): heads[i + 1].start() if i + 1 < len(heads) else len(text)]
            body = body[:re.search(r"^\S", body, re.M).start()] if re.search(r"^\S", body, re.M) else body
            sa_tbl = re.search(r"__tablename__\s*=\s*['\"](\w+)", body)
            if sa_tbl and sa:
                t = tables.setdefault(("sqlalchemy", sa_tbl.group(1)), {"cols": [], "fks": [], "src": f})
                for cn, args in re.findall(r"^\s+(\w+)\s*(?::[^=\n]+)?=\s*(?:\w+\.)?(?:Column|mapped_column)\(([^\n]*)", body, re.M):
                    ty = re.match(r"\s*(?:['\"]\w+['\"]\s*,\s*)?([A-Z]\w*)", args)
                    fk = re.search(r"ForeignKey\(\s*['\"]([\w]+)", args)
                    t["cols"].append((cn, ty.group(1) if ty else "?", "primary_key=True" in args, fk.group(1) if fk else ""))
                    if fk:
                        t["fks"].append(fk.group(1))
            elif dj and re.search(r"Model|AbstractUser|AbstractBaseUser", m.group(2)) and not re.search(r"abstract\s*=\s*True", body):
                t = tables.setdefault(("django", f"{app}.{m.group(1)}" if app else m.group(1)), {"cols": [], "fks": [], "src": f})
                for cn, ty, args in re.findall(r"^[ ]{4}(\w+)\s*=\s*(?:\w+\.)?(\w*Field|ForeignKey|OneToOneField|ManyToManyField)\(([^\n]*)", body, re.M):
                    tgt = ""
                    if ty in ("ForeignKey", "OneToOneField", "ManyToManyField"):
                        a = re.match(r"\s*(?:to\s*=\s*)?(?:['\"]([\w.]+)['\"]|([\w.]+))", args)
                        tgt = (a.group(1) or a.group(2) or "").split(".")[-1] if a else ""
                        tgt = m.group(1) if tgt == "self" else ("User" if tgt == "AUTH_USER_MODEL" else tgt)
                        if tgt:
                            t["fks"].append(("M2M:" if ty == "ManyToManyField" else "") + tgt)
                    t["cols"].append((cn, DJ_TYPES.get(ty, ty.replace("Field", "").lower() or "field"), cn == "id" or "primary_key=True" in args, tgt))


def all_tables(ctx):
    def f(c):
        tables = {}
        for fn in (parse_sql, parse_prisma, parse_py_models):
            try:
                fn(c, tables)
            except Exception:  # noqa: BLE001
                pass
        return tables
    return ctx.memo("tables", f) or {}


def fmt_table(key, t, maxcols):
    cols = t["cols"]
    order = [c for c in cols if c[2]] + [c for c in cols if c[3] and not c[2]] + [c for c in cols if not c[2] and not c[3]]
    shown = order[:maxcols] if maxcols else cols
    s = f"{key[1]}(" + ", ".join(f"{c[0]} {c[1]}" for c in shown)
    if maxcols and len(cols) > maxcols:
        s += f", +{len(cols) - maxcols}"
    s += ")"
    fks = list(dict.fromkeys(t["fks"]))
    return s + (" FK->" + ",".join(fks[:4]) + (f" +{len(fks) - 4}" if len(fks) > 4 else "") if fks else "")


def sec_db(ctx):
    lines = []
    for prefix in [""] + top_dirs(ctx.tree)[:25]:
        node, where = child(ctx.tree, prefix), (f"`{prefix}/` " if prefix else "")
        sb = node.get("supabase") if isinstance(node.get("supabase"), dict) else {}
        mig = sorted(k for k in sb.get("migrations", {}) or {})
        if mig:
            lines.append(f"- {where}Supabase: {len(mig)} migraciones; últimas: " + ", ".join(f"`{m}`" for m in mig[-3:]))
        fn = sorted(sb.get("functions", {}) or {})
        if fn:
            lines.append(f"- {where}Supabase functions: " + ", ".join(fn[:10]))
    tables = all_tables(ctx)
    annex = []
    if tables:
        kinds = Counter(k[0] for k in tables)
        refs = Counter()
        for (_, nm), t in tables.items():
            for fk in set(t["fks"]):
                refs[fk.replace("M2M:", "").lower()] += 1
        score = lambda kv: (len(set(kv[1]["fks"])) + refs.get(kv[0][1].split(".")[-1].lower(), 0), len(kv[1]["cols"]))
        ranked = sorted(tables.items(), key=score, reverse=True)
        n = ctx.lim(6)  # el detalle visual esta en el erDiagram
        lines.append(f"{len(tables)} tablas/modelos (" + ", ".join(f"{k} {v}" for k, v in kinds.items()) + "); más conectadas primero:")
        lines += ["- " + fmt_table(k, t, 6) for k, t in ranked[:n]]
        if len(ranked) > n:
            lines.append(ctx.more(len(ranked) - n))
        cap = ctx.lim(110)
        annex = ["- " + fmt_table(k, t, 0) + f"  `{t['src']}`" for k, t in sorted(tables.items(), key=lambda kv: (kv[0][0], kv[0][1]))[:cap]]
        if len(tables) > cap:
            annex.append(f"… (+{len(tables) - cap} tablas no listadas)")
    else:
        for prefix in [""] + top_dirs(ctx.tree)[:25]:
            node = child(ctx.tree, prefix)
            apps = [d for d, nn in node.items() if isinstance(nn, dict) and ("models.py" in nn or "models" in nn)]
            if "manage.py" in node and apps:
                lines.append(f"- {'`' + prefix + '/` ' if prefix else ''}Django apps con modelos: " + ", ".join(sorted(apps)[:15]))
    lines = lines[:ctx.lim(14)]
    return lines or ["_No se detectó base de datos gestionada en el repo._"], annex


# ---------------------------------------------------------------- C. indice de archivos clave
ENTRY_RE = re.compile(r"(^|/)(manage|main|app|server|index|wsgi|asgi|cli|__main__|bot|worker|run)\.(py|js|ts|mjs|go|rs)$|"
                      r"(^|/)(src/)?(main|index)\.(tsx|jsx)$|(^|/)app/(layout|page)\.(tsx|jsx)$|(^|/)src/App\.(tsx|jsx)$|"
                      r"(^|/)cmd/[^/]+/main\.go$")
CFG_PURPOSE = {
    "package.json": "manifiesto Node: dependencias y scripts", "pyproject.toml": "configuración y dependencias Python",
    "tsconfig.json": "configuración TypeScript", "vercel.json": "despliegue Vercel (crons, rewrites)",
    "render.yaml": "servicios Render", "makefile": "atajos de build/test", "wrangler.toml": "Cloudflare Workers",
    "schema.prisma": "esquema de datos Prisma", "requirements.txt": "dependencias Python", "go.mod": "módulo y dependencias Go",
    "manage.py": "CLI de administración Django", "settings.py": "ajustes Django", "config.toml": "configuración (p. ej. Supabase)",
    "databricks.yml": "bundle Databricks", "pytest.ini": "configuración de pytest", "conftest.py": "fixtures de pytest",
    "readme.md": "documentación principal", "dockerfile": "imagen Docker", "docker-compose.yml": "servicios locales Docker",
    "docker-compose.yaml": "servicios locales Docker",
}
CFG_RE = re.compile(r"^(package\.json|pyproject\.toml|tsconfig\.json|(next|vite|astro|svelte|nuxt|tailwind|playwright|vitest|jest)\.config\.\w+|"
                    r"vercel\.json|render\.yaml|dockerfile.*|docker-compose.*\.ya?ml|makefile|wrangler\.toml|settings\.py|config\.toml|"
                    r"schema\.prisma|requirements\.txt|go\.mod|databricks\.yml|pytest\.ini|conftest\.py|readme\.md|manage\.py)$")
SRC_EXT = {"py", "js", "ts", "tsx", "jsx", "go", "rs", "swift", "java", "kt", "rb", "php", "vue", "svelte", "astro", "sql", "mjs"}
BIG_SKIP = re.compile(r"(^|/)(migrations|static|vendor|public|tests?|__tests__|generated|__generated__|dist|fixtures)/|\.min\.|\.d\.ts$|\.(test|spec)\.|lock")
ENTRY_HINT = {"manage.py": "CLI de administración Django", "wsgi.py": "entrada WSGI", "asgi.py": "entrada ASGI",
              "layout.tsx": "layout raíz (Next app router)", "page.tsx": "página (Next app router)",
              "main.tsx": "arranque de la SPA", "main.py": "punto de entrada", "app.py": "aplicación/servidor", "index.ts": "punto de entrada",
              "index.js": "punto de entrada", "server.js": "servidor", "server.ts": "servidor", "App.tsx": "componente raíz de la SPA"}


def _py_doc(head):
    """Primera linea del docstring de modulo (o del primer comentario util) de un .py."""
    m = re.match(r"\s*(?:#[^\n]*\n\s*)*[rRuUbB]{0,2}(\"\"\"|''')\s*(.*?)(?:\1|\Z)", head, re.S)
    p = next((x for x in m.group(2).splitlines() if x.strip()), "") if m else ""
    if not p:
        for line in head.splitlines()[:12]:
            if line.startswith("#") and not re.match(r"#(!|\s*(-\*-|noqa|type:|pylint|flake8|copyright|license|vim))", line, re.I):
                return line
    return p


def purpose_of(ctx, rel):
    base = rel.rsplit("/", 1)[-1]
    ext = base.rsplit(".", 1)[-1].lower() if "." in base else ""
    head, p = (ctx.read(rel, 6000) if ext in ("py", "js", "ts", "tsx", "jsx", "mjs", "go", "rs", "md", "swift", "sh") else ""), ""
    if ext == "py":
        p = _py_doc(head)
    elif ext in ("js", "ts", "tsx", "jsx", "mjs"):
        m = re.match(r"\s*(?:['\"]use \w+['\"];?\s*)?(?:/\*\*?(.*?)\*/|((?://[^\n]*\n?)+))", head, re.S)
        if m:
            raw = m.group(1) or m.group(2) or ""
            p = next((re.sub(r"^[\s*/]+", "", x) for x in raw.splitlines()
                      if re.sub(r"^[\s*/]+", "", x) and not re.match(r"[\s*/]*(eslint|@\w+|prettier|copyright|spdx)", x, re.I)), "")
    elif ext == "md":
        p = next((x for x in head.splitlines() if x.strip()), "")
    p = clean_purpose(p)
    if p:
        return p
    if base in ENTRY_HINT:
        return ENTRY_HINT[base]
    if base.lower() in CFG_PURPOSE:
        return CFG_PURPOSE[base.lower()]
    cfg = re.match(r"(\w+)\.config\.\w+$", base.lower())
    if cfg:
        return f"configuración de {cfg.group(1)}"
    rd = os.path.dirname(rel) + "/README.md" if os.path.dirname(rel) else ""
    if rd and rd in ctx.fileset and rd != rel:
        h = clean_purpose(next((x for x in ctx.read(rd, 1500).splitlines() if x.strip()), ""))
        if h:
            return f"(carpeta) {h}"
    return "—"


def key_files(ctx):
    def f(c):
        entries = sorted((x for x in c.files if ENTRY_RE.search(x) and x.count("/") <= 4), key=lambda x: (x.count("/"), x))
        cfgs = sorted((x for x in c.files if CFG_RE.match(x.rsplit("/", 1)[-1].lower()) and x.count("/") <= 3), key=lambda x: (x.count("/"), x))
        big = sorted((x for x in c.files if x.rsplit(".", 1)[-1] in SRC_EXT and not BIG_SKIP.search(x) and x not in entries), key=lambda x: -c.size(x))
        return entries, cfgs, big
    return ctx.memo("keyfiles", f) or ([], [], [])


def pick_files(ctx, n, qe, qc):
    entries, cfgs, big = key_files(ctx)
    out = entries[:qe] + cfgs[:qc]
    out += [x for x in big if x not in out][:max(0, n - len(out))]
    out += [x for x in entries[qe:] + cfgs[qc:] if x not in out][:max(0, n - len(out))]
    return out[:n]


def file_line(ctx, x):
    return f"- `{x}` — {purpose_of(ctx, x)} ({max(1, ctx.size(x) // 1024)} KB)"


def sec_files(ctx):
    main = [file_line(ctx, x) for x in pick_files(ctx, ctx.lim(10), 4, 4)]
    annex = [file_line(ctx, x) for x in pick_files(ctx, ctx.lim(40), 10, 12)]
    return main, annex


# ---------------------------------------------------------------- D. servicios externos
# (servicio, dependencias glob normalizadas, prefijos de env, archivos glob)
SERVICES = [
    ("Stripe", ("stripe", "@stripe/*", "*/stripe-go*"), ("STRIPE_",), ()),
    ("Supabase", ("@supabase/*", "supabase", "supabase-py", "*supabase*"), ("SUPABASE_", "NEXT_PUBLIC_SUPABASE_", "VITE_SUPABASE_"), ("supabase/config.toml",)),
    ("Firebase", ("firebase", "firebase-admin", "@firebase/*", "*firebase*"), ("FIREBASE_",), ("firebase.json", ".firebaserc")),
    ("OpenAI", ("openai", "@ai-sdk/openai"), ("OPENAI_",), ()),
    ("Anthropic", ("anthropic", "@anthropic-ai/*", "@ai-sdk/anthropic"), ("ANTHROPIC_",), ()),
    ("Gemini / Google GenAI", ("google-generativeai", "@google/generative-ai", "google-genai", "@google/genai", "@ai-sdk/google"), ("GEMINI_",), ()),
    ("Sentry", ("@sentry/*", "sentry-sdk", "*sentry-go*"), ("SENTRY_",), ()),
    ("Resend", ("resend",), ("RESEND_",), ()),
    ("SendGrid", ("@sendgrid/*", "sendgrid", "*sendgrid-go*"), ("SENDGRID_",), ()),
    ("Twilio", ("twilio", "*twilio-go*"), ("TWILIO_",), ()),
    ("AWS", ("boto3", "botocore", "aws-cdk-lib", "aws-sdk", "@aws-sdk/*", "@aws-cdk/*", "github-com/aws/*", "django-storages"), ("AWS_",), ("cdk.json",)),
    ("Vercel", ("@vercel/*", "vercel"), ("VERCEL_",), ("vercel.json",)),
    ("Render", (), ("RENDER_",), ("render.yaml",)),
    ("Cloudflare", ("wrangler", "@cloudflare/*"), ("CLOUDFLARE_",), ("wrangler.toml", "wrangler.json", "wrangler.jsonc")),
    ("Upstash", ("@upstash/*", "upstash-redis"), ("UPSTASH_",), ()),
    ("Redis", ("redis", "ioredis", "django-redis", "channels-redis", "aioredis", "*go-redis*"), ("REDIS_",), ()),
    ("Celery", ("celery", "django-celery-beat", "django-celery-results"), ("CELERY_",), ()),
    ("PayPal", ("paypal*", "@paypal/*", "paypalrestsdk", "paypal-server-sdk"), ("PAYPAL_",), ()),
    ("Shopify", ("shopify*", "@shopify/*", "shopifyapi"), ("SHOPIFY_",), ()),
    ("Databricks", ("databricks-*", "@databricks/*"), ("DATABRICKS_",), ("databricks.yml",)),
    ("Slack", ("slack-sdk", "slack-bolt", "@slack/*", "*slack-go*"), ("SLACK_",), ()),
    ("Google APIs", ("googleapis", "google-api-python-client", "google-auth*", "google-cloud-*", "@google-cloud/*"), ("GOOGLE_",), ()),
    ("TikTok", ("tiktok*",), ("TIKTOK_",), ()),
    ("Lovable", ("lovable-tagger",), ("LOVABLE_",), ()),
    ("Mux", ("@mux/*", "mux-python"), ("MUX_",), ()),
    ("Backblaze B2", ("b2sdk",), ("B2_", "BACKBLAZE_"), ()),
    ("PostHog", ("posthog*",), ("POSTHOG_",), ()),
    ("PostgreSQL", ("psycopg2*", "psycopg", "pg", "asyncpg", "*pgx*"), ("DATABASE_URL", "POSTGRES_", "PG"), ()),
    ("Docker", (), (), ("Dockerfile", "docker-compose.yml", "docker-compose.yaml", "compose.yaml")),
]


def sec_services(ctx):
    deps, envs, rows = ctx.deps(), ctx.env_names(), []
    for svc, dpats, eprefix, fpats in SERVICES:
        ev = []
        hits = [v for k, v in deps.items() if any(fnmatch.fnmatch(k, p) for p in dpats)]
        byfile = {}
        for h in dict.fromkeys(hits):
            fl, _, nm = h.partition(": ")
            byfile.setdefault(fl, []).append(nm)
        ev += [f"{fl}: {', '.join(nms[:4])}{' …' if len(nms) > 4 else ''}" for fl, nms in list(byfile.items())[:3]]
        en = [n for n, _ in envs if any(n.startswith(p) for p in eprefix)]
        if en:
            ev.append("env: " + ", ".join(en[:3]) + (f" (+{len(en) - 3})" if len(en) > 3 else ""))
        fh = [f for f in ctx.files if f.rsplit("/", 1)[-1] in fpats][:2]
        ev += [f"archivo: {f}" for f in fh]
        if ev:
            rows.append((svc, "; ".join(ev)))
    if not rows:
        return ["_No se detectaron servicios externos (dependencias ni variables de entorno)._"], []
    fmt = lambda r: f"| {r[0]} | {r[1].replace('|', '/')} |"
    head = ["| Servicio | Evidencia |", "|---|---|"]
    n = ctx.lim(10)
    main = head + [fmt(r) for r in rows[:n]] + ([ctx.more(len(rows) - n)] if len(rows) > n else [])
    return main, head + [fmt(r) for r in rows[:ctx.lim(30)]]


# ---------------------------------------------------------------- E. pruebas y ejecucion local
def sec_run(ctx):
    tests, run, ports = [], [], []
    for d, _, scripts, f in ctx.pkgs():
        w = f"`{d}/` " if d else ""
        t = [s for s in scripts if re.match(r"(test|e2e|lint|typecheck|check)", s)]
        r = [s for s in scripts if s in ("dev", "start", "serve", "preview", "build")]
        if t:
            tests.append(f"- {w}npm run " + " · ".join(t[:5]))
        if r:
            run.append(f"- {w}npm run " + " · ".join(r))
        for s, cmd in scripts.items():
            for p in re.findall(r"(?:--port[ =]|\s-p\s?|PORT=)(\d{2,5})(?![\d.:])", str(cmd)):
                ports.append(f"{p} ({f}:{s})")
    base = lambda n: [f for f in ctx.files if f.rsplit("/", 1)[-1].lower() == n]
    py_cfg = base("pytest.ini") + base("conftest.py")
    if not py_cfg:
        py_cfg = [f for f in ctx.named("pyproject.toml", "setup.cfg", "tox.ini") if re.search(r"pytest", ctx.read(f), re.I)]
    if py_cfg:
        tests.append(f"- `pytest` (config: `{py_cfg[0]}`)")
    for f in base("manage.py")[:2]:
        tests.append(f"- `python {f} test`")
        run.append(f"- `python {f} runserver` (puerto 8000 por defecto)")
    for f in base("makefile")[:2]:
        tg = list(dict.fromkeys(re.findall(r"^([A-Za-z0-9_][\w.-]*)\s*:(?!=)", ctx.read(f), re.M)))
        t, r = [x for x in tg if x.startswith(("test", "lint", "check"))], [x for x in tg if x in ("run", "dev", "up", "start", "serve", "build")]
        if t:
            tests.append(f"- `make {t[0]}` ({f}; también: {', '.join(t[1:4]) or '—'})")
        if r:
            run.append(f"- `make {r[0]}` ({f})")
    if base("go.mod"):
        tests.append("- `go test ./...`")
    if base("cargo.toml"):
        tests.append("- `cargo test`")
    if ctx.named("playwright.config.*"):
        tests.append("- `npx playwright test`")
    for f in ctx.named("docker-compose*.y*ml", "compose.y*ml")[:2]:
        run.append(f"- `docker compose -f {f} up`")
        for blk in re.findall(r"ports:\s*\n((?:\s*-\s*.*\n?)+)", ctx.read(f)):
            ports += [f"{m} ({f})" for m in re.findall(r"(\d{2,5}):\d{2,5}", blk)]
    for f in ctx.files:
        if "/" not in f and f.rsplit("/", 1)[-1] in ("dev-env.sh", "dev.sh", "run.sh", "start.sh", "seed-dev.sh"):
            run.append(f"- `./{f}` (script local)")
        if f.rsplit("/", 1)[-1].lower().startswith("dockerfile"):
            ports += [f"{m} ({f}: EXPOSE)" for m in re.findall(r"^\s*EXPOSE\s+(\d{2,5})", ctx.read(f), re.M)]
        if re.match(r"vite\.config\.", f.rsplit("/", 1)[-1]):
            ports += [f"{m} ({f})" for m in re.findall(r"\bport\s*:\s*(\d{2,5})", ctx.read(f))]
    lines = ["**Pruebas:**"] + (tests or ["- no detectado"]) + ["**Levantar:**"] + (run or ["- no detectado"])
    if ports:
        lines.append("**Puertos:** " + ", ".join(dict.fromkeys(ports)))
    lim = ctx.lim(16)
    return (lines if len(lines) <= lim else lines[:lim - 1] + [ctx.more(len(lines) - lim + 1)]), []


# ---------------------------------------------------------------- F. despliegue
def sec_deploy(ctx):
    lines = []
    wf_dir = ctx.root / ".github" / "workflows"
    wfs = sorted(wf_dir.glob("*.y*ml"))[:12] if wf_dir.is_dir() else []
    for p in wfs:
        t = ctx.read(f".github/workflows/{p.name}")
        nm = re.search(r"^name:\s*['\"]?(.+?)['\"]?\s*$", t, re.M)
        on = re.search(r"^(?:on|'on'|\"on\"):[ \t]*(.*)$", t, re.M)
        trig = []
        if on:
            if on.group(1).strip():
                trig = re.findall(r"[\w-]+", on.group(1))
            else:
                blk = t[on.end():]
                blk = blk[:re.search(r"^\S", blk, re.M).start()] if re.search(r"^\S", blk, re.M) else blk
                ind = re.search(r"^( +)\S", blk, re.M)
                trig = re.findall(rf"^{ind.group(1)}([a-z_]+):", blk, re.M) if ind else []
                br = re.search(r"push:.*?branches:\s*(?:\[([^\]]*)\]|((?:\n\s+-\s*\S+)+))", blk, re.S)
                if br and "push" in trig:
                    bn = br.group(1) or ", ".join(re.findall(r"-\s*(\S+)", br.group(2)))
                    trig = [x + (f"({bn.strip()[:40]})" if x == "push" else "") for x in trig]
        jb = re.search(r"^jobs:\s*\n(.*)", t, re.M | re.S)
        jobs = re.findall(r"^ {2}([\w-]+):\s*$", jb.group(1), re.M) if jb else []
        lines.append(f"- `.github/workflows/{p.name}` «{nm.group(1) if nm else p.stem}» on {', '.join(trig) or '?'} · jobs: {', '.join(jobs[:6]) or '?'}")
    for f in ctx.named("vercel.json"):
        try:
            v = json.loads(ctx.read(f))
        except ValueError:
            v = {}
        crons = [f"{c.get('path')} ({c.get('schedule')})" for c in v.get("crons", []) if isinstance(c, dict)]
        rw = [r.get("source", "?") for r in v.get("rewrites", []) if isinstance(r, dict)] if isinstance(v.get("rewrites"), list) else []
        lines.append(f"- `{f}`: Vercel · crons: {', '.join(crons[:4]) or 'ninguno'} · rewrites: {len(rw)}" + (f" ({', '.join(rw[:3])})" if rw else "")
                     + (f" · redirects: {len(v['redirects'])}" if isinstance(v.get("redirects"), list) else ""))
    for f in ctx.named("render.yaml"):
        svc = []
        for m in re.finditer(r"^\s*-\s*type:\s*(\w+)\s*\n((?:\s+.*\n?){0,12})", ctx.read(f), re.M):
            nm = re.search(r"name:\s*(\S+)", m.group(2))
            svc.append(f"{nm.group(1) if nm else '?'} ({m.group(1)})")
        lines.append(f"- `{f}`: Render · servicios: {', '.join(svc[:6]) or '?'}")
    for f in ctx.named("dockerfile*")[:4]:
        t = ctx.read(f)
        aliases = set(re.findall(r"\bAS\s+(\S+)", t, re.I))
        bases = [x for x in re.findall(r"^FROM\s+(?:--\S+\s+)?(\S+)", t, re.M | re.I) if x not in aliases]
        lines.append(f"- `{f}`: base {', '.join(dict.fromkeys(bases))[:60] or '?'}"
                     + (f" · EXPOSE {', '.join(re.findall(r'^EXPOSE\s+(\d+)', t, re.M | re.I))}" if re.search(r"^EXPOSE", t, re.M | re.I) else ""))
    for f in ctx.named("docker-compose*.y*ml", "compose.y*ml")[:3]:
        t = ctx.read(f)
        m = re.search(r"^services:\s*\n(.*)", t, re.M | re.S)
        sv = re.findall(r"^ {2}([\w.-]+):\s*$", re.split(r"^\S", m.group(1), 1, flags=re.M)[0], re.M) if m else []
        lines.append(f"- `{f}`: Compose · servicios: {', '.join(sv[:8]) or '?'}")
    cdk = ctx.named("cdk.json")
    for f in cdk[:2]:
        d = os.path.dirname(f)
        stacks = [x for x in ctx.files if x.startswith(d + "/" if d else "") and re.search(r"(stack|Stack)", x.rsplit("/", 1)[-1]) and x.endswith((".py", ".ts"))]
        lines.append(f"- `{d or '.'}/`: AWS CDK · stacks: {', '.join(stacks[:3]) or '?'}")
    for f in ctx.named("wrangler.toml"):
        t = ctx.read(f)
        nm, main = re.search(r"^name\s*=\s*\"([^\"]+)", t, re.M), re.search(r"^main\s*=\s*\"([^\"]+)", t, re.M)
        binds = Counter(re.findall(r"^\[\[(\w+)\]\]", t, re.M))
        lines.append(f"- `{f}`: Cloudflare Worker {nm.group(1) if nm else '?'}" + (f" (main {main.group(1)})" if main else "")
                     + (f" · bindings: {', '.join(f'{k} {v}' for k, v in binds.items())}" if binds else "")
                     + (" · cron triggers" if re.search(r"^\s*crons\s*=", t, re.M) else ""))
    for f in ctx.named("config.toml"):
        if f.endswith("supabase/config.toml"):
            pid = re.search(r"^project_id\s*=\s*\"([^\"]+)", ctx.read(f), re.M)
            sb = os.path.dirname(f)
            lines.append(f"- `{sb}/`: Supabase · project_id {pid.group(1) if pid else '?'} · "
                         f"{sum(1 for x in ctx.files if x.startswith(sb + '/migrations/'))} migraciones")
    for n, label in (("procfile", "Procfile (Heroku/PaaS)"), ("netlify.toml", "Netlify"), ("fly.toml", "Fly.io"), ("firebase.json", "Firebase Hosting/Functions"),
                     ("serverless.yml", "Serverless Framework"), ("app.yaml", "Google App Engine"), ("databricks.yml", "Databricks bundle"), ("amplify.yml", "AWS Amplify")):
        for f in ctx.named(n)[:2]:
            lines.append(f"- `{f}`: {label}")
    if not lines:
        return ["_No se detectó pipeline de despliegue (workflows, vercel.json, render.yaml, Dockerfile, cdk, wrangler)._"], []
    n = ctx.lim(14)
    return (lines[:n] + ([ctx.more(len(lines) - n)] if len(lines) > n else [])), (lines[:ctx.lim(30)] if len(lines) > n else [])


# ---------------------------------------------------------------- G. puntos calientes (git)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def git_data(ctx):
    log = run_git(ctx.root, "log", "-15", "--no-merges", "--pretty=format:%h%x1f%cs%x1f%s") or ""
    commits = [tuple(x.split("\x1f", 2)) for x in log.splitlines() if x.count("\x1f") == 2]
    raw = run_git(ctx.root, "log", "--since=90.days", "-n", "3000", "--name-only", "--pretty=format:", cap=8_000_000) or ""
    files = Counter(x for x in raw.splitlines() if x and x in ctx.fileset and "lock" not in x.rsplit("/", 1)[-1].lower())
    dirs = Counter()
    for x, c in files.items():
        p = x.split("/")
        dirs["/".join(p[:2]) + "/" if len(p) > 2 else (p[0] + "/" if len(p) > 1 else "(raíz)")] += c
    refs = (run_git(ctx.root, "for-each-ref", "--sort=-committerdate", "--count=14", "--format=%(refname:short)", "refs/remotes") or "").splitlines()
    return {"last": run_git(ctx.root, "log", "-1", "--format=%cs") or "", "commits": commits, "files": files, "dirs": dirs,
            "branches": [r for r in refs if "/" in r and not r.endswith("/HEAD")][:10]}


def sec_hot(ctx):
    if not ctx.git:
        return None
    g = ctx.memo("git", git_data)
    if not g or not g["last"]:
        return None
    main = [f"Último commit: **{g['last']}**"]
    if g["branches"]:
        main += wrap([f"`{b}`" for b in g["branches"]], 120, ", ")
        main[1] = "Ramas remotas activas: " + main[1]
    main.append("Últimos commits:")
    main += [f"- `{h}` {d} {EMAIL_RE.sub('<email>', s)[:90]}" for h, d, s in g["commits"][:ctx.lim(8)]]
    top = g["files"].most_common(15)
    if top:
        w = wrap([f"`{f}` ({c})" for f, c in top[:ctx.lim(10)]], 120, " · ")
        main += ["Archivos más modificados (90 días): " + w[0]] + w[1:]
    if g["dirs"]:
        main.append("Carpetas más activas: " + ", ".join(f"`{d}` ({c})" for d, c in g["dirs"].most_common(8)))
    annex = ["Archivos más modificados (90 días):"] + [f"- `{f}` ({c})" for f, c in top]
    annex += ["Carpetas más activas:"] + [f"- `{d}` ({c})" for d, c in g["dirs"].most_common(12)]
    return main, annex


# ---------------------------------------------------------------- H. estadisticas
LANGS = {"py": "Python", "js": "JavaScript", "jsx": "JavaScript", "mjs": "JavaScript", "cjs": "JavaScript", "ts": "TypeScript", "tsx": "TypeScript",
         "go": "Go", "rs": "Rust", "swift": "Swift", "java": "Java", "kt": "Kotlin", "rb": "Ruby", "php": "PHP", "c": "C", "h": "C", "cpp": "C++",
         "cs": "C#", "sql": "SQL", "html": "HTML", "css": "CSS", "scss": "CSS", "vue": "Vue", "svelte": "Svelte", "astro": "Astro", "md": "Markdown",
         "json": "JSON", "yml": "YAML", "yaml": "YAML", "toml": "TOML", "sh": "Shell", "ipynb": "Notebook"}
TEXTY = {"map", "csv", "txt", "log", "xml", "geojson", "jsonl", "ndjson", "lock", "tsv"}
BINARY = {"png", "jpg", "jpeg", "gif", "webp", "ico", "pdf", "mp4", "mov", "mp3", "wav", "woff", "woff2", "ttf", "eot", "otf", "zip", "gz", "tar",
          "xlsx", "xls", "docx", "pptx", "psd", "ai", "svg", "icns", "pyc", "so", "dylib", "bin", "parquet", "sqlite", "db", "webm", "avif"}


def file_stats(ctx):
    langs, lines_of, read_total = {}, {}, 0
    for f in ctx.files:
        ext = f.rsplit(".", 1)[-1].lower() if "." in f.rsplit("/", 1)[-1] else ""
        if ext in BINARY:
            continue
        sz = ctx.size(f)
        if "lock" in f.rsplit("/", 1)[-1].lower() or ext not in LANGS:
            n = 0
        elif sz <= 300_000 and read_total < 150_000_000 and not ctx.late():
            try:
                with open(ctx.root / f, "rb") as fh:
                    n = fh.read().count(b"\n")
                read_total += sz
            except OSError:
                n = 0
        else:
            n = sz // 40
        if ext in LANGS or ext in TEXTY:
            lines_of[f] = n if ext in LANGS else sz // 40
        lang = LANGS.get(ext, "otros")
        c = langs.setdefault(lang, [0, 0])
        c[0] += 1
        c[1] += n
    return langs, lines_of


def sec_stats(ctx):
    r = ctx.memo("stats", file_stats)
    if not r:
        return None
    langs, lines_of = r
    ranked = sorted(langs.items(), key=lambda kv: -kv[1][1])
    big = sorted((f for f in lines_of), key=lambda f: -ctx.size(f))[:max(3, ctx.lim(8))]
    total = sum(v[1] for v in langs.values())
    main = [f"{len(ctx.files)} archivos · ~{total:,} líneas (aprox.). " + " · ".join(f"{k} {v[0]} arch/~{v[1]:,} l" for k, v in ranked[:6])]
    main += [f"**Los {len(big)} archivos más grandes (NO leerlos enteros; usa grep/rangos):**"]
    main += [f"- `{f}` ({ctx.size(f) // 1024} KB, ~{lines_of[f]:,} l)" for f in big]
    annex = ["| Lenguaje | Archivos | Líneas~ |", "|---|---|---|"] + [f"| {k} | {v[0]} | {v[1]:,} |" for k, v in ranked[:20]]
    return main[:ctx.lim(11)], annex


# ---------------------------------------------------------------- estructura del proyecto (arbol anotado)
TODO_T = "TODO(agent)"
NOISE_DIRS = {"migrations", "vendor"}  # se colapsan siempre: `migrations/ (N archivos)`
DIR_CONV = {"tests": "pruebas", "test": "pruebas", "__tests__": "pruebas", "spec": "pruebas", "migrations": "migraciones de BD",
            "docs": "documentación", "static": "archivos estáticos", "public": "archivos públicos", "templates": "plantillas",
            "fixtures": "datos de prueba", "locale": "traducciones", "locales": "traducciones", "assets": "recursos estáticos"}
KEYNAMES = {"readme.md", "models.py", "urls.py", "views.py", "routes.py", "router.py", "routers.py", "schema.prisma", "route.ts", "route.js",
            "settings.py", "serializers.py", "tasks.py", "admin.py"}
TREE_LINE_RE = re.compile(r"^((?:│   |    )*)(├── |└── )(.*)$")
# (profundidad, colapsar dirs >N archivos, max subcarpetas por carpeta, max carpetas de 1.er nivel; None = todas).
# Se prefiere listar TODAS las carpetas de primer nivel antes que detallar pocas. Las llaves por carpeta (K) son FIJAS: --check-stale las reproduce.
MAIN_K, ANNEX_K = 4, 8
# 5.º campo: (max entradas, min archivos) o None. Una carpeta de 1.er nivel que se colapsaria con >= min archivos se expande SOLO con sus claves
# (key_in + KEY_DIRS, hasta `max` entradas + `… (+N más)`); nunca `dominio/ (N archivos)` a secas salvo ruidosas (SHALLOW_DIRS) o triviales (< min).
ALL = 10**9  # min archivos imposible: ninguna carpeta se expande, todas quedan en 1 linea con sus claves inline
MAIN_TRIES = ((3, 120, 15, None, None), (3, 40, 12, None, None), (2, 25, 10, None, None), (2, 25, 5, None, None), (2, 25, 3, None, None),
              (1, 25, 0, None, (8, 8)), (1, 25, 0, None, (6, 12)), (1, 25, 0, None, (5, 16)), (1, 25, 0, None, (4, 20)), (1, 25, 0, None, (3, 20)),
              (1, 25, 0, None, (3, 25)), (1, 25, 0, None, (3, 30)), (1, 25, 0, None, (3, 40)), (1, 25, 0, None, (3, ALL)), (1, 25, 0, 40, (3, ALL)), (1, 25, 0, 25, (3, ALL)), (1, 25, 0, 12, (3, ALL)))
SHALLOW_DIRS = {"logs", "static", "archive", "branding", "geoip", "media", "assets", "public", "docs", "fixtures", "locale", "locales", "images", "img"}  # ruidosas: solo conteo
KEY_DIRS = ("views", "routes", "app", "src", "lib", "components", "pages", "prisma", "api", "services", "tasks", "templates", "handlers", "controllers", "models")  # por prioridad
KEY_FIRST = ("models.py", "urls.py", "views.py", "routes.py", "router.py", "routers.py", "schema.prisma", "tasks.py", "route.ts", "route.js")  # primero en la vista de claves
ANNEX_TRIES = ((4, 150, None, None, None), (4, 60, None, None, None), (3, 40, None, None, None), (3, 25, None, None, None), (2, 25, None, None, None), (2, 15, None, None, None),
               (1, 15, None, None, (8, 8)), (1, 15, None, None, (6, 20)), (1, 15, None, None, (4, 40)), (1, 15, None, None, (3, ALL)), (1, 15, None, 60, (3, ALL)))


def node_at(tree, rel):
    for part in filter(None, rel.split("/")):
        tree = tree.get(part) if isinstance(tree, dict) else None
    return tree if isinstance(tree, dict) else {}


def _is_key(rel):
    b = rel.rsplit("/", 1)[-1].lower()
    return 0 if (b in KEYNAMES or ENTRY_RE.search(rel)) else 1 if CFG_RE.match(b) else None


def key_in(rel, node, k):
    """Archivos clave (entrypoints, configs, routers, models, README) de una carpeta, los `k` primeros (la raiz admite 4 mas)."""
    base = f"{rel}/" if rel else ""
    prio = lambda n: KEY_FIRST.index(n.lower()) if n.lower() in KEY_FIRST else len(KEY_FIRST)
    ranked = sorted((_is_key(base + n), prio(n), n) for n, v in node.items() if v is None and _is_key(base + n) is not None)
    return [n for _, _, n in ranked][:k + (0 if rel else 4)]


def _md_line(text):
    """Primera linea de prosa del README (sin badges/HTML/tablas); si solo hay titulos, el primer titulo."""
    heads = []
    for l in text.splitlines()[:25]:
        l = l.strip()
        if not l or l.startswith(("![", "[![", "<", "---", "|", "```", "[!")):
            continue
        if not l.startswith("#"):
            return l
        heads.append(l.lstrip("# ").strip())
    return heads[0] if heads else ""


def auto_purpose(ctx, rel, is_dir):
    """Proposito con EVIDENCIA (README, package.json, docstring, convencion conocida) o None. Nunca inventa."""
    base = rel.rsplit("/", 1)[-1]
    if not is_dir:
        if base.lower().startswith("readme"):
            return "documentación"
        p = purpose_of(ctx, rel)
        return None if p == "—" or p.startswith("(carpeta)") else p
    if base.lower() in DIR_CONV:
        return DIR_CONV[base.lower()]
    node, cands = node_at(ctx.tree, rel), []
    rd = next((n for n, v in node.items() if v is None and n.lower() == "readme.md"), None)
    if rd:
        cands.append(_md_line(ctx.read(f"{rel}/{rd}", 3000)))
    if "package.json" in node:
        try:
            cands.append(str(json.loads(ctx.read(f"{rel}/package.json")).get("description") or ""))
        except (ValueError, AttributeError):
            pass
    for f in ("__init__.py", "main.py", "app.py"):
        if f in node:
            cands.append(_py_doc(ctx.read(f"{rel}/{f}", 6000)))
    for c in cands:
        p = clean_purpose(c, 200)
        if len(p) > 60:
            p = p[:60].rsplit(" ", 1)[0].rstrip(",;:.") + "…"
        if p and norm(p) != norm(base):
            return p
    return None


def purpose_for(ctx, rel, is_dir):
    return ctx.purposes.get(rel) or ctx.memo(("pur", rel), lambda c: auto_purpose(c, rel, is_dir))


def structure_lines(ctx, depth, collapse, per_dir, k, top, keyexp=None):
    lines = [f"{ctx.name}/"]
    ann = lambda p, d: f"  # {purpose_for(ctx, p, d) or TODO_T}"

    def inline(node, rel):  # carpeta colapsada pero con sus claves a la vista: `dom/ (N archivos) [models.py, urls.py, views/]`
        keys = key_in(rel, node, k)
        names = keys[:2] + [d + "/" for d in KEY_DIRS if isinstance(node.get(d), dict)] + keys[2:]
        return f" [{', '.join(names[:3])}]" if names else ""

    def rec(node, rel, prefix, level, keys_only=False):
        dirs = sorted((n for n, v in node.items() if isinstance(v, dict)), key=str.lower)
        keys = key_in(rel, node, k)
        if keys_only:  # claves: subcarpetas KEY_DIRS (o las 2 primeras si no hay) + archivos clave, hasta keyexp[0]; el resto en una sola linea `(+N más)`
            dirs = [d for d in KEY_DIRS if d in dirs] or dirs[:2]
            shown = ([(f, False) for f in keys[:2]] + [(d, True) for d in dirs] + [(f, False) for f in keys[2:]])[:keyexp[0]]
            more = sum(1 for _ in node) - len(shown)
            items = shown + [(f"… (+{more} más)", None)] * (more > 0)
        else:
            cap = top if level == 1 else per_dir
            over = max(0, len(dirs) - cap) if cap is not None else 0
            rest = sum(1 for v in node.values() if v is None) - len(keys)
            items = [(d, True) for d in dirs[:cap]] + [(f, False) for f in keys]
            items += [(f"… (+{over} más)", None)] * bool(over) + [(f"… (+{rest} archivos)", None)] * (rest > 0)
        for i, (n, isdir) in enumerate(items):
            con, nxt = ("└── ", "    ") if i == len(items) - 1 else ("├── ", "│   ")
            p = f"{rel}/{n}" if rel else n
            if isdir is None:
                lines.append(prefix + con + n)
            elif not isdir:
                lines.append(prefix + con + n + ann(p, False))
            elif keys_only or n in NOISE_DIRS or (level == 1 and n in SHALLOW_DIRS and depth <= 2):
                lines.append(f"{prefix}{con}{n}/ ({count(node[n])} archivos){ann(p, True)}")
            elif level >= depth or (level >= 2 and count(node[n]) > collapse):
                if keyexp and level == 1 and count(node[n]) >= keyexp[1]:
                    lines.append(f"{prefix}{con}{n}/{ann(p, True)}")
                    rec(node[n], p, prefix + nxt, level + 1, True)
                else:
                    lines.append(f"{prefix}{con}{n}/ ({count(node[n])} archivos){inline(node[n], p) if keyexp and level == 1 and count(node[n]) > 3 else ''}{ann(p, True)}")
            else:
                lines.append(f"{prefix}{con}{n}/{ann(p, True)}")
                rec(node[n], p, prefix + nxt, level + 1)
    rec(ctx.tree, "", "", 1)
    return lines


def render_structure(ctx, budget, tries, k):
    """Arbol anotado que cabe en `budget` lineas: baja profundidad y colapsa carpetas grandes (nunca recorta por la mitad si puede evitarlo)."""
    for t in tries:
        lines = structure_lines(ctx, t[0], t[1], t[2], k, t[3], t[4])
        if len(lines) <= budget:
            return lines
    return lines[:max(1, budget - 1)] + [f"… (+{len(lines) - max(1, budget - 1)} líneas omitidas)"]


def sec_structure(ctx):
    wrap_ = lambda t: ["```text", *t, "```"]
    return (wrap_(render_structure(ctx, max(3, ctx.topo_budget - 2), MAIN_TRIES, MAIN_K)),
            wrap_(render_structure(ctx, ctx.annex_tree, ANNEX_TRIES, ANNEX_K)))


def parse_structure(text):
    """({ruta: (es_carpeta, proposito|None)}, rutas_cubiertas) del bloque auto:structure de un mapa/anexo (None si no hay)."""
    m = re.search(r"<!-- auto:start structure -->(.*?)<!-- auto:end structure -->", text or "", re.S)
    if not m:
        return None
    paths, covered, stack = {}, set(), []
    for line in m.group(1).splitlines():
        t = TREE_LINE_RE.match(line)
        if not t:
            continue
        level, body = len(t.group(1)) // 4, t.group(3)
        name, _, purpose = body.partition("  # ")
        purpose = purpose.strip()
        del stack[level:]
        if name.startswith("…"):
            if "más" in name:
                covered.add("/".join(stack))  # carpeta con subcarpetas sin listar
            continue
        coll = re.search(r" \(\d+ archivos\)(?: \[[^\]]*\])?$", name)
        name = name[:coll.start()] if coll else name
        is_dir = name.endswith("/")
        stack.append(name.rstrip("/"))
        path = "/".join(stack)
        paths[path] = (is_dir, None if not purpose or purpose == TODO_T else purpose)
        if coll:
            covered.add(path)
    return paths, covered


def fresh_paths(ctx, k):
    """Rutas que el arbol debe conocer: carpetas hasta 2.º nivel + archivos clave hasta 3.er nivel (independiente del presupuesto)."""
    out = set()

    def rec(node, rel, level):
        for n, v in node.items():
            if isinstance(v, dict) and level < 2:
                out.add(f"{rel}/{n}" if rel else n)
                rec(v, f"{rel}/{n}" if rel else n, level + 1)
        out.update(f"{rel}/{n}" if rel else n for n in key_in(rel, node, k))
    rec(ctx.tree, "", 0)
    return out


def sec_structure_diagram(ctx):
    """flowchart TB compacto: carpetas de 1.er/2.º nivel CON proposito (max ~20 nodos; una linea por nodo). None si no aporta."""
    ids, lines = {"": "R"}, []
    add = lambda path, label, parent: (ids.__setitem__(path, f"n{len(ids)}"), lines.append(f'    {ids[parent]} --> {ids[path]}["{mm_label(label, 70)}"]'))
    l1 = [d for d in top_dirs(ctx.tree) if d not in NOISE_DIRS]
    for d in l1:  # 1.er nivel con proposito
        p = purpose_for(ctx, d, True)
        if p and len(ids) < 20:
            add(d, f"{d} — {p}", "")
    for d in l1:  # 2.º nivel con proposito informativo (no la convencion generica "pruebas"/"plantillas"...)
        for c in top_dirs(ctx.tree[d]):
            p = purpose_for(ctx, f"{d}/{c}", True)
            if c not in NOISE_DIRS and p and p not in DIR_CONV.values() and len(ids) < 19:
                if d not in ids:
                    add(d, f"{d}/", "")
                add(f"{d}/{c}", f"{d}/{c} — {p}", d)
    if len(ids) < 4:
        return None
    return ["```mermaid", "flowchart TB", f'    R["{mm_label(ctx.name + "/")}"]', *lines, "```"], []


# ---------------------------------------------------------------- diagramas automaticos (Mermaid)
def mm_id(s, prefix="t"):
    """Identificador Mermaid seguro: solo [A-Za-z0-9_] (agency.Campaign -> agency_Campaign)."""
    s = re.sub(r"\W", "_", str(s)) or prefix
    return s if re.match(r"[A-Za-z_]", s) else f"{prefix}_{s}"


def mm_label(s, n=40):
    """Texto seguro para etiquetas entre comillas (sin comillas, saltos ni corchetes angulares)."""
    return re.sub(r'["\n\r<>]', " ", str(s)).strip()[:n]


ER_TYPES = (("uuid", "uuid"), ("timestamp", "datetime"), ("datetime", "datetime"), ("date", "date"), ("bool", "boolean"),
            ("bigint", "int"), ("int", "int"), ("serial", "int"), ("float", "float"), ("double", "float"), ("real", "float"),
            ("numeric", "decimal"), ("decimal", "decimal"), ("money", "decimal"), ("json", "json"), ("bytea", "binary"),
            ("blob", "binary"), ("binary", "binary"))


def er_type(t):
    t = str(t).lower()
    return next((v for k, v in ER_TYPES if k in t), "string")


def er_relations(tables):
    """[(padre, hijo, etiqueta, cardinalidad)] entre tablas conocidas; resuelve nombres cortos (Django/Prisma/SQL)."""
    by_full = {k[1]: k for k in tables}
    by_short = {}
    for k in tables:
        by_short.setdefault(k[1].split(".")[-1].lower(), []).append(k)

    def resolve(tgt, src):
        if tgt in by_full:
            return by_full[tgt]
        cands = by_short.get(tgt.split(".")[-1].lower(), [])
        app = src[1].split(".")[0] if "." in src[1] else None
        same = [c for c in cands if app and c[1].startswith(app + ".")]
        return (same or cands)[0] if len(same or cands) == 1 else None

    rels, seen, fk_types = [], set(), {}

    def add(parent, child, label, card):
        key = (parent, child, label, card)
        if key not in seen:
            seen.add(key)
            rels.append(key)

    for k, t in tables.items():
        covered = set()
        for name, typ, _pk, tgt in t["cols"]:
            dst = tgt and resolve(tgt, k)
            if not dst:
                continue
            covered.add(tgt.split(".")[-1].lower())
            pk = next((c[1] for c in tables[dst]["cols"] if c[2]), "")
            fk_types[(k, name)] = er_type(pk) if pk and pk not in ("fk", "o2o") else "int"
            if typ == "m2m":
                add(k, dst, name, "}o--o{")
            else:
                add(dst, k, name, "||--o|" if typ == "o2o" else "||--o{")
        for fk in dict.fromkeys(t["fks"]):
            m2m = fk.startswith("M2M:")
            tgt = fk.replace("M2M:", "")
            dst = resolve(tgt, k)
            if dst and tgt.split(".")[-1].lower() not in covered:
                add(k, dst, "m2m", "}o--o{") if m2m else add(dst, k, "fk", "||--o{")
    return rels, fk_types


def er_diagram(tables, rels, fk_types, n_max, c_max, c_min, n_min, budget):
    """Lineas de un erDiagram que caben en `budget`: prefiere columnas (c_max..c_min) y recorta entidades."""
    deg = Counter()
    for p, c, _, _ in rels:
        deg[p] += 1
        deg[c] += 1
    ranked = sorted(tables, key=lambda k: (-deg[k], -len(tables[k]["cols"]), k[1]))[:n_max]
    ids, used = {}, set()
    for k in ranked:
        base, i = mm_id(k[1]), 2
        nm = base
        while nm in used:
            nm, i = f"{base}_{i}", i + 1
        used.add(nm)
        ids[k] = nm

    def build(n, c):
        keep = ranked[:n]
        out = ["erDiagram"]
        for p, ch, lab, card in rels:
            if p in keep and ch in keep:
                out.append(f'    {ids[p]} {card} {ids[ch]} : "{mm_label(lab, 24)}"')
        for k in keep:
            cols = tables[k]["cols"]
            order = [x for x in cols if x[2]] + [x for x in cols if x[3] and not x[2]] + [x for x in cols if not x[2] and not x[3]]
            order = [x for x in order if x[1] != "m2m" and x[1] != x[3]]  # M2M y relaciones Prisma no son columnas
            out.append(f"    {ids[k]} {{")
            for name, typ, pk, tgt in order[:c]:
                t = fk_types.get((k, name)) if typ in ("fk", "o2o") else er_type(typ)
                out.append(f"        {t or 'int'} {mm_id(name, 'c')}" + (" PK" if pk else " FK" if tgt else ""))
            out.append("    }")
        return out

    if not ranked:
        return None, 0
    n_lo = min(n_min, len(ranked))
    for c in range(c_max, c_min - 1, -1):
        for n in range(len(ranked), n_lo - 1, -1):
            lines = build(n, c)
            if len(lines) + 2 <= budget:
                return lines, n
    n = len(ranked)
    while n > 3 and len(build(n, c_min)) + 2 > budget:
        n -= 1
    return build(n, c_min), n


def sec_er(ctx):
    tables = all_tables(ctx)
    if not tables:
        return None
    rels, fk_types = er_relations(tables)
    # el ER tiene prioridad sobre las listas auto (no sobre el arbol anotado): su presupuesto no baja de ~40 lineas al apretar el mapa
    main, n_main = er_diagram(tables, rels, fk_types, 18, 6, 2, 10, max(min(40, ctx.max_lines // 8), ctx.lim(70)))
    annex, _ = er_diagram(tables, rels, fk_types, 60, 6, 2, 40, ctx.max_lines)  # no depende de la escala del principal
    fence = lambda ls: ["```mermaid"] + ls + ["```"]
    note = f"_{n_main} de {len(tables)} entidades (las más conectadas); relaciones solo entre ellas." + (" Completo en el anexo._" if ctx.annex else "_")
    return ([note] if len(tables) > n_main else []) + fence(main), (fence(annex) if annex and ctx.annex else [])


DEPLOY_KEYS = (("Vercel", r"vercel"), ("Render", r"render"), ("AWS", r"aws|ecr|ecs|cdk|fargate"), ("Docker", r"docker"),
               ("Cloudflare", r"cloudflare|wrangler"), ("Fly.io", r"fly(ctl)?"), ("Netlify", r"netlify"), ("Firebase", r"firebase"),
               ("Supabase", r"supabase"), ("Databricks", r"databricks"))


def sec_deploy_diagram(ctx):
    """flowchart pequeno (<= 12 nodos) solo con piezas detectadas: workflows de GitHub -> plataformas."""
    plats = {}  # nombre -> etiqueta
    if ctx.named("vercel.json"):
        plats["Vercel"] = "Vercel"
    for f in ctx.named("render.yaml")[:1]:
        names = re.findall(r"^\s*-\s*type:\s*(\w+)\s*\n(?:\s+.*\n?){0,12}?\s+name:\s*(\S+)", ctx.read(f), re.M)
        plats["Render"] = "Render" + (": " + ", ".join(n for _, n in names[:3]) if names else "")
    for f in ctx.named("cdk.json")[:1]:
        d = os.path.dirname(f)
        stacks = [x for x in ctx.files if x.startswith(d + "/" if d else "") and re.search(r"stack", x.rsplit("/", 1)[-1], re.I) and x.endswith((".py", ".ts"))]
        farg = any(re.search(r"fargate|ApplicationLoadBalancedFargate", ctx.read(x), re.I) for x in stacks[:4])
        plats["AWS"] = "AWS CDK" + (" (ECS Fargate)" if farg else "")
    if ctx.named("dockerfile*"):
        plats["Docker"] = "Docker (imagen)"
    for f in ctx.named("wrangler.toml")[:1]:
        nm = re.search(r"^name\s*=\s*\"([^\"]+)", ctx.read(f), re.M)
        plats["Cloudflare"] = "Cloudflare Worker" + (f": {nm.group(1)}" if nm else "")
    if ctx.named("fly.toml"):
        plats["Fly.io"] = "Fly.io"
    if ctx.named("netlify.toml"):
        plats["Netlify"] = "Netlify"
    if ctx.named("firebase.json"):
        plats["Firebase"] = "Firebase"
    if any(f.endswith("supabase/config.toml") for f in ctx.files):
        plats["Supabase"] = "Supabase (migraciones)"
    if ctx.named("databricks.yml"):
        plats["Databricks"] = "Databricks bundle"
    if ctx.has_dep("lovable-tagger"):
        plats["Lovable"] = "Lovable"
    if not plats:
        return None
    wf_dir = ctx.root / ".github" / "workflows"
    wfs = sorted(wf_dir.glob("*.y*ml"))[:12] if wf_dir.is_dir() else []
    wf_text = {p.name: ctx.read(f".github/workflows/{p.name}").lower() for p in wfs}
    nodes = ["Dev"]
    lines = ["flowchart LR", '    Dev["git push / PR"]']
    if wfs:
        names = ", ".join(p.name for p in wfs[:3]) + (f" +{len(wfs) - 3}" if len(wfs) > 3 else "")
        lines.append(f'    Dev --> GH["GitHub Actions: {mm_label(names, 60)}"]')
    for key, label in list(plats.items())[:10]:
        pat = dict(DEPLOY_KEYS).get(key)
        via_gh = bool(wfs and pat and any(re.search(pat, t) for t in wf_text.values()))
        lines.append(f'    {"GH" if via_gh else "Dev"} --> {mm_id(key)}["{mm_label(label)}"]')
    return ["```mermaid"] + lines + ["```"], []


def sec_related(ctx):
    return (["Sugeridos (mismo remoto/owner/carpeta/prefijo): " + "; ".join(ctx.related)] if ctx.related
            else ["_Sin vecinos sugeridos (ejecuta --batch o deja otros mapas en el mismo directorio)._"]), []
