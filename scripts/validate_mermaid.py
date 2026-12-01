#!/usr/bin/env python3
"""
validate_mermaid.py - Valida los bloques ```mermaid de un mapa de contexto (y su anexo). Solo stdlib.

Uso: validate_mermaid.py MAPA.md [MAS.md ...] [--light] [--json] [--no-annex]
  Si junto al mapa existe <stem>.anexo.md, tambien se valida (salvo --no-annex).
Validador (en este orden):
  1. mmdc real (mermaid-cli): variable MMDC, ~/.local/share/context-forge-mmdc/node_modules/.bin/mmdc, `mmdc` en PATH.
     Renderiza todos los bloques en UNA corrida; si falla, biseca para decir que bloques fallan.
     Instalar: bash scripts/setup_mermaid_validator.sh
  2. Validador ligero (sin node): sintaxis basica de flowchart / erDiagram / sequenceDiagram + balance de corchetes y comillas.
     Es mas estricto en algunos puntos (tipos de erDiagram conocidos) y menos completo que mmdc.
Exit: 0 todo valido, 1 hay bloques invalidos, 2 error (archivo ilegible, etc.).
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HOME_MMDC = Path.home() / ".local" / "share" / "context-forge-mmdc"
FIRST_WORDS = {"flowchart", "graph", "erDiagram", "sequenceDiagram", "classDiagram", "stateDiagram", "stateDiagram-v2", "gantt", "pie",
               "journey", "mindmap", "timeline", "gitGraph", "quadrantChart", "xychart-beta", "block-beta", "sankey-beta", "requirementDiagram",
               "C4Context", "C4Container", "C4Component", "C4Dynamic", "architecture-beta", "packet-beta", "kanban"}
ER_TYPES = {"string", "int", "integer", "float", "double", "decimal", "boolean", "bool", "uuid", "datetime", "date", "time", "timestamp",
            "json", "text", "binary", "bigint", "varchar", "char", "number", "blob", "money", "real", "serial", "smallint", "bytea", "enum"}
CARD = r"(?:\|\||\|o|\}o|\}\|)(?:--|\.\.)(?:\|\||o\||o\{|\|\{)"
SEQ_ARROW = r"(?:-->>|->>|--x|-x|--\)|-\)|-->|->)"
FLOW_SKIP = re.compile(r"^(subgraph\b|end$|direction\b|style\b|classDef\b|class\b|click\b|linkStyle\b|%%|accTitle|accDescr)")


# ---------------------------------------------------------------- extraccion
def extract_blocks(path):
    """[{file, n, line, type, text}] de los ```mermaid de un .md (line = linea de la primera linea del diagrama)."""
    blocks, cur, start = [], None, 0
    for i, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if cur is None and re.match(r"^\s*```mermaid\s*$", raw):
            cur, start = [], i + 1
        elif cur is not None and re.match(r"^\s*```\s*$", raw):
            blocks.append({"file": str(path), "n": len(blocks) + 1, "line": start, "text": "\n".join(cur)})
            cur = None
        elif cur is not None:
            cur.append(raw)
    if cur is not None:
        blocks.append({"file": str(path), "n": len(blocks) + 1, "line": start, "text": "\n".join(cur), "unclosed": True})
    for b in blocks:
        b["type"] = first_word(b["text"])
    return blocks


def first_word(text):
    body = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    for l in body.splitlines():
        if l.strip() and not l.strip().startswith("%%"):
            return l.split()[0]
    return ""


# ---------------------------------------------------------------- mmdc real
def find_mmdc():
    for c in (os.environ.get("MMDC"), str(HOME_MMDC / "node_modules" / ".bin" / "mmdc"), shutil.which("mmdc")):
        if c and os.access(c, os.X_OK):
            return c
    return None


def mmdc_cmd(mmdc, inp, out):
    cmd = [mmdc, "-q", "-i", str(inp), "-o", str(out)]
    pj = HOME_MMDC / "pptr.json"
    if pj.is_file():
        cmd[1:1] = ["-p", str(pj)]
    return cmd


def run_group(mmdc, blocks, timeout=180):
    """(ok, mensaje, infra_error) de renderizar estos bloques en una corrida de mmdc (modo markdown)."""
    with tempfile.TemporaryDirectory(prefix="cf-mmd-") as d:
        md = Path(d) / "in.md"
        md.write_text("\n".join(f"```mermaid\n{b['text']}\n```\n" for b in blocks), encoding="utf-8")
        try:
            r = subprocess.run(mmdc_cmd(mmdc, md, Path(d) / "out.md"), capture_output=True, text=True, timeout=timeout, cwd=d)
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, f"{type(e).__name__}: {e}", True
        msg = (r.stderr + r.stdout).strip()
        svgs = list(Path(d).glob("out-*.svg"))
        bomb = any("Syntax error in text" in p.read_text(encoding="utf-8", errors="ignore") for p in svgs)
        if r.returncode == 0 and not bomb and len(svgs) >= len(blocks):
            return True, "", False
        infra = bool(re.search(r"(?i)could not find|failed to launch|executable doesn|ENOENT|no usable sandbox|browser", msg)) and "Parse error" not in msg
        return False, summarize(msg or ("Syntax error in text" if bomb else "error desconocido")), infra


def summarize(msg):
    lines = [l.strip() for l in msg.splitlines() if l.strip()]
    err = next((l for l in lines if re.search(r"(?i)parse error|error:|syntax error|lexical error", l)), lines[0] if lines else "error desconocido")
    exp = next((l for l in lines if l.startswith("Expecting")), "")
    ctx = next((lines[i + 1] for i, l in enumerate(lines) if l == err and i + 1 < len(lines) and not lines[i + 1].startswith(("Expecting", "-"))), "")
    return " | ".join(x for x in (err, ctx, exp[:140]) if x)[:320]


def validate_real(mmdc, blocks):
    """{indice: None | mensaje}. Corrida unica; si falla, biseca (el bloque 1 que falla corta mmdc, por eso se divide)."""
    res = {}

    def go(idx):
        sub = [blocks[i] for i in idx]
        ok, msg, infra = run_group(mmdc, sub)
        if ok:
            res.update({i: None for i in idx})
        elif infra:
            raise RuntimeError(msg)
        elif len(idx) == 1:
            line = re.search(r"line (\d+)", msg)
            res[idx[0]] = msg + (f" [línea real ~{blocks[idx[0]]['line'] + int(line.group(1)) - 1}]" if line else "")
        else:
            h = len(idx) // 2
            go(idx[:h])
            go(idx[h:])

    if blocks:
        go(list(range(len(blocks))))
    return res


# ---------------------------------------------------------------- validador ligero
def strip_quotes(s):
    return re.sub(r'"[^"\n]*"', '""', s)


def light_flowchart(lines):
    errs, subs, ends = [], 0, 0
    if not re.match(r"(flowchart|graph)(\s+(TD|TB|BT|RL|LR))?\s*;?$", lines[0].strip()):
        errs.append("cabecera de flowchart inválida (usa `flowchart LR` o `flowchart TD`)")
    for n, raw in enumerate(lines[1:], 2):
        l = raw.strip()
        if not l or l.startswith("%%"):
            continue
        if l.count('"') % 2:
            errs.append(f"línea {n}: comillas sin cerrar")
            continue
        q = strip_quotes(l)
        if re.match(r"subgraph\b", l):
            subs += 1
            continue
        if l == "end":
            ends += 1
            continue
        if FLOW_SKIP.match(l):
            continue
        stack = []
        for ch in q:
            if ch in "([{":
                stack.append(ch)
            elif ch in ")]}":
                if not stack or "([{".index(stack.pop()) != ")]}".index(ch):
                    errs.append(f"línea {n}: paréntesis/corchetes desbalanceados")
                    stack = None
                    break
        if stack:
            errs.append(f"línea {n}: corchete o paréntesis sin cerrar")
            continue
        if stack is None:
            continue
        if re.search(r'\w\[(?![\[(/\\>])[^\]"]*[(){}]', l):
            errs.append(f"línea {n}: paréntesis/llaves en una etiqueta sin comillas (usa A[\"texto (x)\"])")
        # ids de nodo: quita etiquetas, flechas y textos de arista
        t = re.sub(r"\[\[.*?\]\]|\[\(.*?\)\]|\(\(.*?\)\)|\(\[.*?\]\)|\[.*?\]|\(.*?\)|\{.*?\}", " ", q)
        t = re.sub(r"\|[^|]*\|", " ", t)
        t = re.sub(r"(--|==|-\.)\s+[^>]*?\s+(-->|==>|\.->|---|===)", " ", t)
        t = re.sub(r"<?(?:-{2,}|={2,}|-\.+-?)[>xo]?|-\.->|~~~", " ", t)
        for tok in re.split(r"[\s&;]+", t):
            if not tok or tok == ":::":
                continue
            tok = tok.split(":::")[0]
            if tok and not re.fullmatch(r"[A-Za-z0-9_]+", tok):
                errs.append(f"línea {n}: id de nodo ilegal `{tok}` (solo letras, números y _)")
            elif tok == "end":
                errs.append(f"línea {n}: `end` en minúscula no puede ser id de nodo")
    if subs != ends:
        errs.append(f"subgraph/end desbalanceados ({subs} subgraph, {ends} end)")
    return errs


def light_er(lines):
    errs, inside = [], None
    for n, raw in enumerate(lines[1:], 2):
        l = raw.strip()
        if not l or l.startswith("%%"):
            continue
        if inside:
            if l == "}":
                inside = None
                continue
            m = re.fullmatch(r"(\S+)\s+([A-Za-z_][\w\-]*)(?:\s+((?:PK|FK|UK)(?:\s*,\s*(?:PK|FK|UK))*))?(?:\s+\"[^\"]*\")?", l)
            if not m:
                errs.append(f"línea {n}: atributo mal formado `{l}` (formato: tipo nombre [PK|FK|UK])")
            elif m.group(1).lower() not in ER_TYPES:
                errs.append(f"línea {n}: tipo desconocido `{m.group(1)}` (usa string/int/uuid/datetime/boolean/...)")
            continue
        m = re.fullmatch(r"([A-Za-z_][\w\-]*)\s*\{", l)
        if m:
            inside = m.group(1)
        elif re.fullmatch(r"[A-Za-z_][\w\-]*", l):
            continue
        elif re.fullmatch(rf"([A-Za-z_]\w*)\s+{CARD}\s+([A-Za-z_]\w*)\s*:\s*(\"[^\"]+\"|\w+)", l):
            continue
        else:
            errs.append(f"línea {n}: sintaxis de erDiagram inválida `{l[:60]}`")
    if inside:
        errs.append(f"entidad `{inside}` sin cerrar con }}")
    return errs


def light_sequence(lines):
    errs, depth = [], 0
    for n, raw in enumerate(lines[1:], 2):
        l = raw.strip()
        if not l or l.startswith("%%") or l == "autonumber" or l.startswith("title"):
            continue
        if re.match(r"(participant|actor)\s+\w+(\s+as\s+.+)?$", l):
            continue
        if re.match(r"(participant|actor)\b", l):
            errs.append(f"línea {n}: participante ilegal (id solo [A-Za-z0-9_]; usa `participant X as Nombre largo`)")
        elif re.match(r"(loop|alt|opt|par|critical|break|rect)\b", l):
            depth += 1
        elif l == "end":
            depth -= 1
            if depth < 0:
                errs.append(f"línea {n}: `end` sin bloque abierto")
                depth = 0
        elif re.match(r"(else|and|option)\b", l) or re.match(r"(activate|deactivate)\s+\w+$", l) or re.match(r"Note (over|left of|right of)\s+[\w,\s]+:\s*\S", l):
            continue
        else:
            m = re.fullmatch(rf"(\w+)\s*({SEQ_ARROW})\s*[+-]?(\w+)\s*:\s*(.*)", l)
            if not m:
                errs.append(f"línea {n}: mensaje de secuencia inválido `{l[:60]}` (formato: A->>B: texto; ids sin espacios)")
            elif not m.group(4).strip():
                errs.append(f"línea {n}: mensaje sin texto")
            elif ";" in m.group(4):
                errs.append(f"línea {n}: `;` dentro del texto del mensaje rompe Mermaid (usa coma)")
    if depth > 0:
        errs.append(f"{depth} bloque(s) loop/alt/opt sin `end`")
    return errs


def light_check(text):
    """[errores] de un bloque con el validador ligero."""
    body = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    lines = [l for l in body.splitlines() if l.strip() and not l.strip().startswith("%%")]
    if not lines:
        return ["bloque vacío"]
    w = lines[0].split()[0]
    if w not in FIRST_WORDS:
        return [f"tipo de diagrama desconocido `{w}`"]
    if w in ("flowchart", "graph"):
        return light_flowchart(lines)
    if w == "erDiagram":
        return light_er(lines)
    if w == "sequenceDiagram":
        return light_sequence(lines)
    return []  # otros tipos: solo la primera palabra


def validate_light(blocks):
    return {i: ("; ".join(light_check(b["text"])[:3]) or None) for i, b in enumerate(blocks)}


# ---------------------------------------------------------------- orquestacion
def collect(paths, annex=True):
    files = []
    for p in paths:
        files.append(Path(p))
        a = Path(p).with_name(Path(p).stem + ".anexo.md")
        if annex and not Path(p).name.endswith(".anexo.md") and a.is_file():
            files.append(a)
    blocks = []
    for f in files:
        blocks += extract_blocks(f)
    return files, blocks


def validate(paths, light=False, annex=True):
    t0 = time.time()
    files, blocks = collect(paths, annex)
    used, note, res = "ligero", "", None
    mmdc = None if light else find_mmdc()
    if not light and not mmdc:
        note = "mmdc no encontrado (instala con scripts/setup_mermaid_validator.sh); se usó el validador ligero"
    if mmdc and blocks:
        try:
            res = validate_real(mmdc, blocks)
            ver = subprocess.run([mmdc, "--version"], capture_output=True, text=True).stdout.strip()
            used = f"mmdc {ver} (Chrome del sistema)"
        except RuntimeError as e:
            note = f"mmdc no pudo ejecutarse ({str(e)[:120]}); se usó el validador ligero"
    elif mmdc:
        used = "mmdc (sin bloques que validar)"
    if res is None and used == "ligero":
        res = validate_light(blocks)
    for i, b in enumerate(blocks):
        b["error"] = res.get(i) if res else None
        b["ok"] = b["error"] is None and not b.get("unclosed")
        if b.get("unclosed"):
            b["error"] = "bloque ```mermaid sin cerrar"
    return {"validator": used, "note": note, "files": [str(f) for f in files], "blocks": blocks,
            "ok": all(b["ok"] for b in blocks), "seconds": round(time.time() - t0, 2)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Valida los bloques mermaid de un mapa de contexto (y su anexo).")
    ap.add_argument("maps", nargs="+", help="mapa(s) .md")
    ap.add_argument("--light", action="store_true", help="fuerza el validador ligero (sin node)")
    ap.add_argument("--json", action="store_true", help="salida JSON")
    ap.add_argument("--no-annex", action="store_true", help="no valida el anexo junto al mapa")
    a = ap.parse_args(argv)
    for m in a.maps:
        if not Path(m).is_file():
            print(f"ERROR: no existe {m}", file=sys.stderr)
            return 2
    try:
        r = validate(a.maps, a.light, not a.no_annex)
    except (OSError, UnicodeDecodeError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    bad = [b for b in r["blocks"] if not b["ok"]]
    if a.json:
        print(json.dumps({**r, "blocks": [{k: b.get(k) for k in ("file", "n", "line", "type", "ok", "error")} for b in r["blocks"]]},
                         ensure_ascii=False, indent=2))
    else:
        print(f"Validador: {r['validator']}" + (f"  [{r['note']}]" if r["note"] else ""))
        for b in r["blocks"]:
            print(f"{'OK  ' if b['ok'] else 'FAIL'} {Path(b['file']).name}: bloque {b['n']} (línea {b['line']}, {b['type'] or '?'})"
                  + ("" if b["ok"] else f" -> {b['error']}"))
        print(f"{len(r['blocks'])} bloques, {len(bad)} inválidos, {r['seconds']} s")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
