#!/usr/bin/env python3
"""
generate_context_map.py - Generador de "mapas de contexto" v3 para agentes (solo stdlib).

Modos:
  generar (default)      generate_context_map.py [target] [--output P] [--stdout] [--name N] [--owner B]
  --check-stale MAP      compara el commit del mapa con HEAD y la deriva del arbol "Estructura del proyecto" (exit 0 al dia, 1 viejo, 2 error)
  --list-todo MAP        imprime las secciones TODO(agent), las entradas del arbol sin proposito y los diagramas obligatorios que faltan (exit 1 si hay, 0 si no, 2 error)
  --check-diagrams MAP   valida todos los bloques mermaid del mapa y su anexo (scripts/validate_mermaid.py; exit 0/1/2)
  --batch LISTA --out-dir DIR   un mapa (+ anexo) por proyecto + DIR/README.md indice

Salida: mapa principal (<= 350 lineas) + anexo opcional <stem>.anexo.md (<= 700 lineas) en el mismo directorio.
Solo LEE el repo destino. Solo escribe en --output / --out-dir (o target/context-map.md si no se da nada).
Nunca incluye codigo fuente ni valores de variables de entorno (jamas abre .env). Secciones en context_sections.py.
"""

import argparse
import fnmatch
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import context_sections as S  # noqa: E402

VERSION, FORMAT = "3.2", 3
ANNEX_MAX = 700  # el erDiagram completo (~300 lineas) vive en el anexo; el resto sigue siendo ~400
TODO = "<!-- TODO(agent) -->"
CONFIG_GLOBS = S.CONFIG_GLOBS
run_git, read_text = S.run_git, S.read_text

# (encabezado, bloque auto | None, pista TODO | None). Orden canonico del mapa principal.
H_STRUCT = "Estructura del proyecto"
H_FLOW, H_ARCH, H_SEQ = "Flujo de datos / arquitectura", "Diagrama de arquitectura / flujo de datos", "Diagramas de secuencia"
SECTIONS = [
    ("Propósito", None, "1-2 frases: qué hace el proyecto y para quién."),
    (H_FLOW, None, "3-8 líneas de texto: de dónde entran los datos, qué los transforma, dónde se guardan y quién los consume (el dibujo va en la sección siguiente)."),
    (H_ARCH, None, "OBLIGATORIO: un `flowchart` mermaid (máx ~25 nodos, nombres reales del código): clientes, app y módulos, APIs, servicios internos, BD, colas/cron, integraciones externas y auth. Ver skill `fill_context_map`."),
    (H_SEQ, None, "OBLIGATORIO: 1-2 `sequenceDiagram` de flujos clave reales (login, petición principal, sync/job, pago, webhook; máx ~15 mensajes). Si de verdad no aplica: una línea `N/A: <razón>`."),
    ("Stack y señales", "stack", None),
    (H_STRUCT, "structure", None),
    ("Diagrama de estructura", "structure-diagram", None),
    ("Dominios (carpetas de primer nivel)", "domains", None),
    ("Responsabilidad de cada dominio", None, "Por dominio: responsabilidad, entrypoints, reglas de aislamiento."),
    ("Glosario de dominio", None, "5-15 entradas `término: significado` con el vocabulario propio del negocio/código."),
    ("Dónde cambiar X", None, "4-8 recetas concretas: `agregar un endpoint -> archivos a tocar`, `agregar una tabla -> migración + modelo + ...`."),
    ("Rutas / endpoints / páginas", "routes", None),
    ("Base de datos", "db", None),
    ("Diagrama de base de datos", "er", None),
    ("Servicios externos", "services", None),
    ("Índice de archivos clave", "files", None),
    ("Comandos útiles", "commands", None),
    ("Pruebas y cómo correr en local", "run", None),
    ("Variables de entorno (solo nombres)", "env", None),
    ("Pipeline de despliegue", "deploy", None),
    ("Diagrama de despliegue", "deploy-diagram", None),
    ("Despliegue", None, "Dónde y cómo se despliega (Vercel, Render, Supabase...), ramas, secretos (solo dónde viven)."),
    ("Puntos calientes y cambios recientes", "hot", None),
    ("Estadísticas rápidas", "stats", None),
    ("Convenciones", None, "Estilo, nombres, estructura de tests, flujo de PR."),
    ("Trampas conocidas", None, "Cosas que rompen fácil o no son obvias."),
    ("Riesgos / no tocar", None, "Zonas delicadas (pagos, auth, migraciones, datos reales) y qué NO hacer sin pedido explícito."),
    ("Mapas relacionados", "related", "Enlaces a otros mapas de `$CONTEXT_MAPS_DIR` por nombre (p. ej. frontend <-> backend) y por qué se relacionan."),
    ("Bot dueño", None, "Bot responsable y cómo escalar."),
    ("Guía para agentes", "guide", None),
]
# bloque -> (funcion, titulo en el anexo | None)
AUTO = {
    "stack": (S.sec_stack, None), "structure": (S.sec_structure, "Estructura del proyecto (árbol profundo)"),
    "structure-diagram": (S.sec_structure_diagram, None), "domains": (S.sec_domains, None),
    "routes": (S.sec_routes, "Rutas completas"), "db": (S.sec_db, "Tablas completas (columnas y relaciones)"),
    "services": (S.sec_services, "Servicios externos (evidencia)"), "files": (S.sec_files, "Índice de archivos clave (top 40)"),
    "commands": (S.sec_commands, None), "run": (S.sec_run, None), "env": (S.sec_env, "Variables de entorno (todas, solo nombres)"),
    "deploy": (S.sec_deploy, "Pipeline de despliegue (detalle)"), "hot": (S.sec_hot, "Puntos calientes (ampliado)"),
    "stats": (S.sec_stats, "Estadísticas por lenguaje"), "related": (S.sec_related, None),
    "er": (S.sec_er, "Diagrama de base de datos (completo)"), "deploy-diagram": (S.sec_deploy_diagram, None),
}
GUIDE = [
    "1. Lee este mapa primero (mira antes el diagrama de arquitectura); ubica la carpeta de tu tarea. Abre el anexo solo si necesitas rutas/tablas/índice completos.",
    "2. Abre solo los archivos de ese dominio (README, configs, entrypoints). No leas enteros los archivos listados como más grandes.",
    "3. Al terminar el job, corre `--check-stale`, regenera lo auto y actualiza a mano solo lo afectado (skill `update_context_map`).",
]


def block(name, body):
    return f"<!-- auto:start {name} -->\n{body}\n<!-- auto:end {name} -->"


# ---------------------------------------------------------------- documento
def front_matter(ctx, owner, notes, annex_name):
    root = ctx.root
    remote = re.sub(r"://[^@/]+@", "://", run_git(root, "remote", "get-url", "origin") or "")  # nunca credenciales
    fm = {
        "project": ctx.name, "path": str(root), "repo": remote, "owner_bot": owner or "",
        "branch": run_git(root, "rev-parse", "--abbrev-ref", "HEAD") or "",
        "commit": run_git(root, "rev-parse", "--short", "HEAD") or "",
        "last_commit_date": run_git(root, "log", "-1", "--format=%cs") or "",
        "files_total": str(len(ctx.files)),
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "generator_version": VERSION, "map_format": str(FORMAT), "annex": annex_name or "none",
    }
    if notes:
        fm["notes"] = notes
    return "---\n" + "\n".join(f"{k}: {v}" for k, v in fm.items()) + "\n---\n"


def assemble(ctx, results, owner, notes):
    """Mapa principal a partir de los resultados de cada seccion."""
    out = [front_matter(ctx, owner, notes, ctx.annex), f"# Mapa de contexto: {ctx.name}", "",
           f"> Consulta este mapa ANTES de leer o editar código. Solo metadatos, nunca código fuente. Máximo {ctx.max_lines} líneas."]
    out.append(f"> Detalle largo (índice de archivos, rutas y tablas completas): [{ctx.annex}]({ctx.annex}) — ábrelo solo si hace falta."
               if ctx.annex else "> (Sin anexo: generado con --stdout.)")
    out += ["> Bloques `auto:` se regeneran con `scripts/generate_context_map.py`; el resto lo rellena un agente (marcas `TODO(agent)`).", ""]
    for head, blk, hint in SECTIONS:
        if blk and results.get(blk) is None and (blk != "guide" or "guide" in results):
            continue  # seccion omitida (p. ej. sin git)
        out.append(f"## {head}")
        if blk is None or hint:
            out.append(owner_body(owner) if head == "Bot dueño" and owner else f"{TODO} {hint}")
        if blk == "guide":
            out += [block("guide", "\n".join(GUIDE))]
        elif blk:
            out.append(block(blk, "\n".join(results[blk][0])))
        out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def owner_body(owner):
    return f"**{owner}**"


def assemble_annex(ctx, results, main_name):
    lines = [f"# Anexo del mapa de contexto: {ctx.name}", "",
             f"> Detalle largo del mapa principal [{main_name}]({main_name}). Solo se abre si hace falta. Máximo {ANNEX_MAX} líneas.", ""]
    shown = {b: r[1] for b, r in results.items() if r and r[1] and AUTO.get(b, (0, None))[1]}
    # guardia: el anexo nunca pasa de ANNEX_MAX lineas (recorta el bloque mas largo)
    while sum(len(v) + 5 for v in shown.values()) + len(lines) > ANNEX_MAX:
        k = max((x for x in shown if x not in ("er", "structure")), key=lambda x: len(shown[x]), default=None)  # ER (quedaria invalido) y arbol (se presupuesta aparte) no se recortan
        if k is None or len(shown[k]) <= 3:
            break
        shown[k] = shown[k][:max(0, len(shown[k]) - 10)] + ["… (recortado por presupuesto)"]
    for blk, (_, title) in AUTO.items():
        if blk in shown:
            lines += [f"## {title}", block(blk, "\n".join(shown[blk])), ""]
    return "\n".join(lines).rstrip("\n") + "\n"


# ---------------------------------------------------------------- fusion (regeneracion idempotente)
AUTO_RE = re.compile(r"<!-- auto:start ([\w-]+) -->.*?<!-- auto:end \1 -->", re.S)
OBSOLETE = {"diagram", "topology"}  # bloques auto retirados: su seccion se elimina al migrar
MM_RE = re.compile(r"```mermaid\n(.*?)```\n?", re.S)
FM_RE = re.compile(r"\A---\n.*?\n---\n", re.S)


def split_doc(text):
    m = FM_RE.match(text)
    fm = m.group(0) if m else ""
    parts = re.split(r"(?m)^(?=## )", text[len(fm):])
    return fm, parts[0], [(p.split("\n", 1)[0].strip()[3:].strip(), p) for p in parts[1:]]


def merge_maps(new, old):
    """Regenera front matter, preambulo y bloques auto; conserva el contenido existente de cada seccion;
    anade las secciones/bloques nuevos (p. ej. al migrar v2 -> v3) con su TODO(agent)."""
    if not AUTO_RE.search(old):
        return new
    fm_n, pre_n, sec_n = split_doc(new)
    fm_o, _, sec_o = split_doc(old)
    fresh = {m.group(1): m.group(0) for m in AUTO_RE.finditer(new)}
    owner = re.search(r"^owner_bot: (.+)$", fm_o, re.M)
    if owner and re.search(r"^owner_bot: *$", fm_n, re.M):
        fm_n = re.sub(r"^owner_bot: *$", lambda _: f"owner_bot: {owner.group(1)}", fm_n, count=1, flags=re.M)
    new_blocks = {h: [m.group(1) for m in AUTO_RE.finditer(s)] for h, s in sec_n}
    out, moved = [], {}
    old_heads = {h for h, _ in sec_o}
    for h, s in sec_o:
        kinds = [m.group(1) for m in AUTO_RE.finditer(s)]
        if any(k in OBSOLETE for k in kinds) or (kinds and h in AUTO_ONLY and not any(k in fresh for k in kinds)):
            continue  # v3.0/3.1 -> 3.2: adios al diagrama/topologia de carpetas (vuelve como "Estructura del proyecto"); ER/despliegue sin datos ya no se dibujan
        if h == H_FLOW and not ({H_ARCH, H_SEQ} & old_heads):
            s = _move_mermaid(s, moved)
        s = AUTO_RE.sub(lambda m: fresh.get(m.group(1), m.group(0)), s)
        have = {m.group(1) for m in AUTO_RE.finditer(s)}
        missing = [fresh[b] for b in new_blocks.get(h, []) if b not in have]
        if missing:
            s = s.rstrip("\n") + "\n" + "\n".join(missing) + "\n\n"
        out.append((h, s))
    have_h, prev = {h for h, _ in out}, None
    for h, s in sec_n:
        if h not in have_h:
            if h in moved:
                s = re.sub(r"<!-- TODO\(agent\) -->[^\n]*", lambda _: moved[h].rstrip("\n"), s, count=1)
            idx = next((i + 1 for i, (hh, _) in enumerate(out) if hh == prev), 0)
            out.insert(idx, (h, s))
            have_h.add(h)
        prev = h
    return fm_n + pre_n + "".join(s.rstrip("\n") + "\n\n" for _, s in out).rstrip("\n") + "\n"


AUTO_ONLY = {"Diagrama de base de datos", "Diagrama de despliegue", "Diagrama de estructura"}


def _move_mermaid(sec, moved):
    """Si la seccion vieja de flujo tiene UN solo mermaid (flowchart/graph o sequenceDiagram) lo mueve a la seccion nueva."""
    found = MM_RE.findall(sec)
    m = MM_RE.search(sec)
    if len(found) != 1 or "📦" in found[0]:
        return sec  # varios o el viejo diagrama automatico: que lo reubique el agente
    first = next((l.split()[0] for l in found[0].splitlines() if l.strip() and not l.strip().startswith("%%")), "")
    dest = H_ARCH if first in ("flowchart", "graph") else H_SEQ if first == "sequenceDiagram" else None
    if dest:
        moved[dest] = m.group(0)
        return sec.replace(m.group(0), "")
    return sec


def parse_fm(text):
    m = FM_RE.match(text)
    return dict(l.split(": ", 1) for l in m.group(0).splitlines()[1:-1] if ": " in l) if m else {}


def related_for(name, repo_root, owner, remote, siblings):
    """Vecinos sugeridos: mismo namespace del remoto, mismo bot, misma carpeta padre o mismo prefijo de nombre."""
    ns = lambda r: (re.split(r"[:/]", re.sub(r"(\.git)?$", "", r))[-2:-1] or [""])[0].lower()
    out = []
    for s in siblings:
        if s["name"] == name:
            continue
        why = []
        if remote and s.get("repo") and ns(remote) and ns(remote) == ns(s["repo"]):
            why.append("mismo remoto/organización")
        if owner and s.get("owner") == owner:
            why.append("mismo bot")
        if s.get("path") and Path(s["path"]).expanduser().parent == Path(repo_root).parent:
            why.append("misma carpeta")
        if len(name.split("-")[0]) > 2 and s["name"].split("-")[0] == name.split("-")[0]:
            why.append("mismo prefijo")
        if why:
            out.append(f"[{s['name']}]({s['name']}.md) ({', '.join(why)})")
    return out[:8]


def sibling_maps(map_dir, extra=()):
    sibs = {e["name"]: e for e in extra}
    for p in sorted(Path(map_dir).glob("*.md")) if Path(map_dir).is_dir() else []:
        if p.name == "README.md" or p.name.endswith(".anexo.md"):
            continue
        fm = parse_fm(read_text(p, 4000))
        if fm.get("project"):
            sibs.setdefault(p.stem, {"name": p.stem, "path": fm.get("path", ""), "repo": fm.get("repo", ""), "owner": fm.get("owner_bot", "")})
    return list(sibs.values())


def build_map(root, name=None, owner="", max_lines=350, notes="", existing=None, annex_name=None, siblings=(), tree_lines=70, old_annex=None):
    """(texto_principal_ya_fusionado, texto_anexo | None). Nunca aborta por una seccion que falle."""
    root = Path(root).resolve()
    ctx = S.Ctx(root, name or root.name, max_lines, annex_name)
    ctx.tree_lines = tree_lines
    for old in (old_annex, existing):  # propositos ya rellenados: se conservan por ruta (el principal gana)
        ctx.purposes.update({p: pu for p, (_, pu) in (S.parse_structure(old) or ({}, 0))[0].items() if pu})
    remote = re.sub(r"://[^@/]+@", "://", run_git(root, "remote", "get-url", "origin") or "")
    ctx.related = related_for(ctx.name, root, owner, remote, siblings)
    # lineas que el agente aun va a escribir: textos TODO (~40) y los dos diagramas obligatorios (~60)
    todo = existing is None or any(TODO in b for h, b in split_doc(existing)[2] if h not in (H_ARCH, H_SEQ))
    diag = existing is None or bool(diagram_issues(existing))
    reserve = (min(40, max_lines // 5) if todo else 0) + (min(60, max_lines // 5) if diag else 0)
    text = results = None
    for scale in (1.0, 0.7, 0.45, 0.3, 0.15):
        ctx.scale = scale
        results = {b: S.safe(fn, ctx) for b, (fn, _) in AUTO.items() if b != "structure"}
        ctx.topo_budget = 1
        results["structure"] = S.safe(S.sec_structure, ctx)
        if scale <= 0.45:  # presupuesto muy ajustado: omite el Mermaid de carpetas (el arbol de texto es el primario) y secciones sin datos
            results["structure-diagram"] = None
            results = {b: (None if S.is_empty(r) else r) for b, r in results.items()}
        if scale <= 0.3:  # ultimo recurso: tambien sin vecinos ni estadisticas
            results.update({"related": None, "stats": None})
        if scale <= 0.15:  # lo ultimo en caer: la guia (vive tambien en el README del framework)
            results["guide"] = None
        fixed = len(_final(assemble(ctx, results, owner, notes), existing).splitlines()) - 1
        ctx.topo_budget = min(tree_lines, max(tree_lines if max_lines >= 250 else 5, max_lines - fixed - reserve))  # el arbol tiene prioridad: piso = tree_lines (70); si no cabe, el bucle de `scale` recorta antes las listas
        results["structure"] = S.safe(S.sec_structure, ctx)
        text = _final(assemble(ctx, results, owner, notes), existing)
        if len(text.splitlines()) <= max_lines:  # la reserva solo la absorbe el arbol; tras rellenar, regenerar reequilibra
            break
    if len(text.splitlines()) > max_lines:
        print(f"⚠️  {ctx.name}: el mapa tiene {len(text.splitlines())} líneas (> {max_lines}); recorta secciones rellenadas a mano.", file=sys.stderr)
    return text, (assemble_annex(ctx, results, f"{Path(annex_name).name.replace('.anexo', '')}") if annex_name else None)


S_TODO_RE = re.compile(re.escape(TODO))


def _final(new, existing):
    return merge_maps(new, existing) if existing else new


def generate(root, name, owner, max_lines, notes, dest, siblings=(), tree_lines=70):
    """Construye y escribe mapa + anexo (si hay destino). Devuelve el texto del mapa principal."""
    existing = dest.read_text(encoding="utf-8") if dest and dest.exists() else None
    annex_name = f"{dest.stem}.anexo.md" if dest else None
    old_annex = (dest.parent / annex_name).read_text(encoding="utf-8") if dest and (dest.parent / annex_name).exists() else None
    text, annex = build_map(root, name, owner, max_lines, notes, existing, annex_name, siblings, tree_lines, old_annex)
    if dest:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        (dest.parent / annex_name).write_text(annex, encoding="utf-8")
    return text


# ---------------------------------------------------------------- list-todo / check-stale
def diagram_issues(text):
    """[(seccion, motivo)] de los diagramas OBLIGATORIOS (arquitectura y secuencia) ausentes o vacios, aunque no haya TODO."""
    secs, out = dict(split_doc(text)[2]), []
    fences = lambda sec: [b.strip().splitlines() for b in MM_RE.findall(sec)]
    body = lambda b: [l for l in b[1:] if l.strip() and not l.strip().startswith("%%")]
    arch = secs.get(H_ARCH)
    if arch is None:
        out.append((H_ARCH, "sección ausente: regenera el mapa"))
    elif not any(b and b[0].split()[:1] in (["flowchart"], ["graph"]) and len(body(b)) >= 2 for b in fences(arch)):
        out.append((H_ARCH, "falta un flowchart con contenido"))
    seq = secs.get(H_SEQ)
    if seq is None:
        out.append((H_SEQ, "sección ausente: regenera el mapa"))
    elif not (re.search(r"(?m)^N/A:\s*\S", seq) or any(b and b[0].split()[:1] == ["sequenceDiagram"] and
                                                         any(re.search(r"-[->)x]", l) and ":" in l for l in body(b)) for b in fences(seq))):
        out.append((H_SEQ, "falta un sequenceDiagram con mensajes (o una línea `N/A: <razón>`)"))
    return out


def list_todo(map_path):
    try:
        text = Path(map_path).read_text(encoding="utf-8")
    except OSError as e:
        print(f"ERROR: no se puede leer el mapa: {e}", file=sys.stderr)
        return 2
    pending = {h: "" for h, s in split_doc(text)[2] if TODO in s}
    for h, why in diagram_issues(text):
        pending[h] = pending.get(h) or f" ({why})"
    for h, why in pending.items():
        print(f"TODO: {h}{why}")
    main_t = tree_todo(text)
    annex_t = [p for p in tree_todo(_read_annex(map_path, text)) if p not in main_t]
    for p in main_t:
        print(f"TODO(árbol): {p}  # {S.TODO_T}")
    for p in annex_t[:40]:
        print(f"TODO(árbol, anexo): {p}  # {S.TODO_T}")
    if len(annex_t) > 40:
        print(f"  … (+{len(annex_t) - 40} entradas más del anexo)")
    n = len(main_t) + len(annex_t)
    print(f"{len(pending)} secciones pendientes · {len(main_t)} entradas del árbol sin propósito (+{len(annex_t)} solo en el anexo)" if pending or n
          else "Sin secciones TODO(agent) ni entradas de árbol pendientes")
    return 1 if pending or n else 0


def tree_todo(text):
    """Rutas del bloque auto:structure con `# TODO(agent)` (propósito sin rellenar)."""
    return [p for p, (_, pu) in ((S.parse_structure(text) or ({}, 0))[0]).items() if pu is None]


def _read_annex(map_path, text=None):
    mp = Path(map_path)
    name = parse_fm(text or "").get("annex", "none")
    f = mp.with_name(name if name not in ("none", "") else mp.stem + ".anexo.md")
    return read_text(f, 2_000_000) if f.is_file() else ""


def check_diagrams(map_path, light=False):
    try:
        import validate_mermaid as V
    except ImportError as e:  # noqa: BLE001
        print(f"ERROR: falta scripts/validate_mermaid.py: {e}", file=sys.stderr)
        return 2
    return V.main([str(map_path)] + (["--light"] if light else []))


def check_stale(map_path, target=None):
    try:
        fm = parse_fm(Path(map_path).read_text(encoding="utf-8"))
    except OSError as e:
        print(f"ERROR: no se puede leer el mapa: {e}", file=sys.stderr)
        return 2
    repo, old = Path(target or fm.get("path", "")), fm.get("commit", "")
    if not old or not repo.is_dir():
        print("ERROR: el mapa no tiene commit/path válidos en el front matter", file=sys.stderr)
        return 2
    head = run_git(repo, "rev-parse", "--short", "HEAD")
    if not head or run_git(repo, "cat-file", "-t", old) != "commit":
        print(f"ERROR: no se puede comparar {old} con HEAD en {repo}", file=sys.stderr)
        return 2
    text = Path(map_path).read_text(encoding="utf-8")
    drift = structure_drift(map_path, text, repo)
    if run_git(repo, "rev-parse", old) == run_git(repo, "rev-parse", "HEAD"):
        if drift and (drift[0] or drift[1]):
            print(f"VIEJO (estructura): mapa en {old} = HEAD, pero el árbol del repo cambió (cambios sin commit)")
            print_drift(drift)
            return 1
        print(f"AL DÍA: mapa en {old} = HEAD de {repo.name}")
        return 0
    log = run_git(repo, "log", "--oneline", f"{old}..HEAD") or ""
    files = (run_git(repo, "diff", "--name-only", old, "HEAD") or "").splitlines()
    dirs = lambda ref: set((run_git(repo, "ls-tree", "-d", "--name-only", ref) or "").splitlines())
    cfg = [f for f in files if any(fnmatch.fnmatch(Path(f).name.lower(), g.lower()) for g in CONFIG_GLOBS)
           or "/migrations/" in f or f.endswith(("urls.py", "models.py", ".prisma"))]
    print(f"VIEJO: mapa en {old}, HEAD en {head} ({len(log.splitlines())} commits, {len(files)} archivos)")
    print("Commits:\n" + "\n".join("  " + l for l in log.splitlines()[:20]))
    print("Archivos cambiados:\n" + "\n".join("  " + f for f in files[:30]) + (f"\n  … (+{len(files) - 30})" if len(files) > 30 else ""))
    print("Carpetas de primer nivel tocadas: " + (", ".join(sorted({f.split('/')[0] for f in files if '/' in f})) or "ninguna"))
    new_d, gone = dirs("HEAD") - dirs(old), dirs(old) - dirs("HEAD")
    print("Carpetas nuevas: " + (", ".join(sorted(new_d)) or "ninguna") + " | eliminadas: " + (", ".join(sorted(gone)) or "ninguna"))
    print("Archivos de config/rutas/modelos cambiados: " + (", ".join(cfg[:15]) or "ninguno"))
    print_drift(drift)
    return 1


def structure_drift(map_path, text, repo):
    """(nuevas, desaparecidas) del arbol "Estructura del proyecto" vs el repo, o None si el mapa no tiene el bloque.
    Compara carpetas de 1.º-2.º nivel + archivos clave; usa el anexo (arbol mas profundo) si existe. Ignora los propositos."""
    annex = _read_annex(map_path, text)
    parsed = S.parse_structure(annex) or S.parse_structure(text)
    if not parsed:
        return None
    paths, covered = parsed
    ctx = S.Ctx(repo, "x")
    fresh = S.fresh_paths(ctx, S.ANNEX_K if S.parse_structure(annex) else S.MAIN_K)
    exists = set(ctx.fileset) | {"/".join(f.split("/")[:i]) for f in ctx.files for i in range(1, f.count("/") + 1)}
    hidden = lambda p: any(c == "" or p.startswith(c + "/") for c in covered)  # bajo una carpeta colapsada / con "(+N mas)"
    return sorted(p for p in fresh if p not in paths and not hidden(p)), sorted(p for p in paths if p not in exists)


def print_drift(drift):
    if drift is None:
        print("Estructura: el mapa no tiene bloque `structure` (regenera para añadir \"Estructura del proyecto\")")
    elif not (drift[0] or drift[1]):
        print("Estructura: sin deriva (carpetas y archivos clave coinciden con el mapa)")
    else:
        print(f"Estructura: DERIVA ({len(drift[0])} nuevas, {len(drift[1])} desaparecidas; un movimiento sale como desaparecida + nueva)")
        print("".join(f"  + {p}\n" for p in drift[0][:30]) + "".join(f"  - {p}\n" for p in drift[1][:30]), end="")


# ---------------------------------------------------------------- batch
def batch(list_file, out_dir, max_lines, tree_lines=70):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    for line in read_text(list_file).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        name, path, owner, notes = (c.strip() for c in (line.split("\t") + ["", "", "", ""])[:4])
        entries.append((name, path, owner, notes))
    extra = [{"name": n, "path": str(Path(p).expanduser()), "owner": o, "repo": run_git(Path(p).expanduser(), "remote", "get-url", "origin") or ""}
             for n, p, o, _ in entries if n and Path(p).expanduser().is_dir()]
    sibs = sibling_maps(out_dir, extra)
    rows, errors = [], 0
    for name, path, owner, notes in entries:
        repo = Path(path).expanduser()
        if not name or not repo.is_dir():
            print(f"⚠️  {name or '?'}: ruta inválida ({path})", file=sys.stderr)
            rows.append((name or "?", path, "", owner, "ERROR", ""))
            errors += 1
            continue
        try:
            text = generate(repo, name, owner, max_lines, notes, out_dir / f"{name}.md", sibs, tree_lines)
        except Exception as e:  # noqa: BLE001 - un proyecto roto no frena al resto
            print(f"⚠️  {name}: {type(e).__name__}: {e}", file=sys.stderr)
            rows.append((name, str(repo), "", owner, "ERROR", ""))
            errors += 1
            continue
        fm = parse_fm(text)
        rows.append((name, fm.get("path", ""), fm.get("repo", ""), owner, fm.get("commit", ""), fm.get("generated_at", "")))
        print(f"✅ {name} -> {out_dir / (name + '.md')} (+ anexo)")
    idx = ["# Mapas de contexto", "", "| Proyecto | Ruta | Repo | Bot dueño | Commit | Fecha |", "|---|---|---|---|---|---|"]
    idx += [f"| [{n}]({n}.md) | `{p}` | {r} | {o} | {c} | {d} |" for n, p, r, o, c, d in rows]
    (out_dir / "README.md").write_text("\n".join(idx) + "\n", encoding="utf-8")
    return 1 if errors else 0


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description="Genera/verifica mapas de contexto v3.1 (solo lectura sobre el repo).")
    ap.add_argument("target", nargs="?", default=None, help="repo destino (default: cwd)")
    ap.add_argument("--output", help="archivo de salida (+ <stem>.anexo.md al lado); no se escribe nada en el repo destino")
    ap.add_argument("--stdout", action="store_true", help="imprime el mapa principal (sin anexo, si no hay --output)")
    ap.add_argument("--name", help="nombre del proyecto (default: nombre de carpeta)")
    ap.add_argument("--owner", default="", help="bot dueño del proyecto")
    ap.add_argument("--max-lines", type=int, default=350, help="presupuesto del mapa principal (default 350; el anexo tiene su tope de 700)")
    ap.add_argument("--tree-lines", type=int, default=70, help="tope de líneas del árbol \"Estructura del proyecto\" en el principal (default 70; el piso es 50 si hay material)")
    ap.add_argument("--check-stale", metavar="MAP", help="compara el commit del mapa con HEAD y detecta deriva del árbol de estructura")
    ap.add_argument("--list-todo", metavar="MAP", help="lista secciones y entradas del árbol con TODO(agent) pendientes (exit 1 si hay)")
    ap.add_argument("--check-diagrams", metavar="MAP", help="valida los bloques mermaid del mapa y su anexo (exit 0 validos, 1 invalidos, 2 error)")
    ap.add_argument("--light", action="store_true", help="con --check-diagrams: fuerza el validador ligero (sin mmdc/node)")
    ap.add_argument("--batch", metavar="LISTA.tsv", help="nombre<TAB>ruta<TAB>bot<TAB>notas")
    ap.add_argument("--out-dir", help="carpeta de salida para --batch")
    a = ap.parse_args(argv)

    if a.list_todo:
        return list_todo(a.list_todo)
    if a.check_diagrams:
        return check_diagrams(a.check_diagrams, a.light)
    if a.check_stale:
        return check_stale(a.check_stale, a.target)
    if a.batch:
        if not a.out_dir:
            ap.error("--batch requiere --out-dir")
        return batch(a.batch, a.out_dir, a.max_lines, a.tree_lines)

    root = Path(a.target or Path.cwd()).resolve()
    if not root.is_dir():
        print(f"ERROR: {root} no es una carpeta", file=sys.stderr)
        return 2
    dest = Path(a.output) if a.output else (None if a.stdout else root / "context-map.md")
    sibs = sibling_maps(dest.parent) if dest else []
    text = generate(root, a.name or root.name, a.owner, a.max_lines, "", dest, sibs, a.tree_lines)
    if dest:
        print(f"✅ Mapa generado en: {dest.resolve()} (+ {dest.stem}.anexo.md)", file=sys.stderr if a.stdout else sys.stdout)
    if a.stdout:
        print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
