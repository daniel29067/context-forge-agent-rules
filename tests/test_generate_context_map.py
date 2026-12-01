import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
SCRIPT = SCRIPTS / "generate_context_map.py"
sys.path.insert(0, str(SCRIPTS))
import validate_mermaid as V  # noqa: E402
SECRET = "SUPERSECRETVALUE123"


def sh(cwd, *cmd):
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True,
                   env={"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "HOME": str(cwd),
                        "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t"})


def gen(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def make_repo(base, name="proj", big=False):
    repo = Path(base) / name
    (repo / "web").mkdir(parents=True)
    (repo / "supabase" / "migrations").mkdir(parents=True)
    (repo / "web" / "package.json").write_text('{"scripts":{"dev":"astro dev"},"dependencies":{"astro":"1"}}')
    (repo / "web" / "astro.config.mjs").write_text("export default {}")
    (repo / "supabase" / "migrations" / "001_init.sql").write_text("select 1;")
    (repo / ".env.example").write_text("API_KEY=\nDB_URL=postgres://x\n")
    (repo / ".env").write_text(f"API_KEY={SECRET}\nREAL_ONLY=1\n")
    (repo / ".gitignore").write_text("ignored_dir/\n")
    (repo / "ignored_dir").mkdir()
    (repo / "ignored_dir" / "x.txt").write_text("x")
    if big:
        for i in range(30):
            (repo / "src" / f"m{i}").mkdir(parents=True, exist_ok=True)
            for j in range(10):
                (repo / "src" / f"m{i}" / f"f{j}.py").write_text("")
    sh(repo, "git", "init", "-q")
    sh(repo, "git", "add", "-A")
    sh(repo, "git", "commit", "-q", "-m", "init")
    return repo


class GeneratorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.repo = make_repo(self.base)

    def test_output_does_not_touch_target(self):
        out = self.base / "maps" / "proj.md"
        r = gen(str(self.repo), "--output", str(out), "--owner", "bot-x")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(out.exists())
        self.assertFalse((self.repo / "context-map.md").exists())
        status = subprocess.run(["git", "status", "--porcelain"], cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(status.stdout, "")

    def test_default_writes_in_target(self):
        self.assertEqual(gen(str(self.repo)).returncode, 0)
        self.assertTrue((self.repo / "context-map.md").exists())

    def test_front_matter_and_stack(self):
        text = gen(str(self.repo), "--stdout", "--owner", "bot-x").stdout
        self.assertTrue(text.startswith("---\n"))
        for key in ("project: proj", "path:", "repo:", "owner_bot: bot-x", "branch:", "commit:",
                    "generated_at:", "generator_version:"):
            self.assertIn(key, text)
        self.assertIn("Astro", text)
        self.assertIn("Supabase", text)
        self.assertIn("1 migraciones", text)
        self.assertNotIn("ignored_dir", text)  # respeta .gitignore
        self.assertIn("TODO(agent)", text)

    def test_env_names_only(self):
        text = gen(str(self.repo), "--stdout").stdout
        self.assertIn("API_KEY", text)
        self.assertIn("DB_URL", text)
        self.assertNotIn(SECRET, text)
        self.assertNotIn("REAL_ONLY", text)  # .env real nunca se lee
        self.assertNotIn("postgres://x", text)  # ni valores del example

    def test_max_lines(self):
        big = make_repo(self.base, "big", big=True)
        text = gen(str(big), "--stdout", "--max-lines", "120").stdout
        self.assertLessEqual(len(text.splitlines()), 120)
        self.assertIn("archivos)", text)
        self.assertLessEqual(len(gen(str(big), "--stdout").stdout.splitlines()), 350)

    def test_check_stale(self):
        out = self.base / "m.md"
        gen(str(self.repo), "--output", str(out))
        self.assertEqual(gen("--check-stale", str(out)).returncode, 0)
        (self.repo / "newdir").mkdir()
        (self.repo / "newdir" / "a.py").write_text("")
        (self.repo / "web" / "package.json").write_text("{}")
        sh(self.repo, "git", "add", "-A")
        sh(self.repo, "git", "commit", "-q", "-m", "second")
        r = gen("--check-stale", str(out))
        self.assertEqual(r.returncode, 1)
        self.assertIn("newdir", r.stdout)
        self.assertIn("package.json", r.stdout)
        self.assertEqual(gen("--check-stale", str(self.base / "nope.md")).returncode, 2)

    def test_batch_index_and_preserve(self):
        lst = self.base / "l.tsv"
        lst.write_text(f"# comentario\nproj\t{self.repo}\tbot-x\tnotas\nbad\t/no/existe\tbot-y\t\n")
        out = self.base / "out"
        self.assertEqual(gen("--batch", str(lst), "--out-dir", str(out)).returncode, 1)  # 1 ruta mala
        m = out / "proj.md"
        text = m.read_text()
        self.assertIn("auto:start stack", text)
        m.write_text(text.replace("## Propósito\n<!-- TODO(agent) -->", "## Propósito\nMi propósito rellenado."))
        (self.repo / "extra").mkdir()
        (self.repo / "extra" / "a.py").write_text("")
        sh(self.repo, "git", "add", "-A")
        sh(self.repo, "git", "commit", "-q", "-m", "more")
        gen("--batch", str(lst), "--out-dir", str(out))
        new = m.read_text()
        self.assertIn("Mi propósito rellenado.", new)
        self.assertIn("extra/", new)  # bloque auto regenerado
        self.assertEqual(new.count("auto:start stack"), 1)
        idx = (out / "README.md").read_text()
        self.assertIn("| [proj](proj.md)", idx)
        self.assertIn("bot-x", idx)
        self.assertIn("ERROR", idx)


ARCH_OK = "```mermaid\nflowchart LR\n    Web[\"Navegador\"] --> API[\"Django: core.urls\"]\n    API --> DB[(PostgreSQL)]\n```"
SEQ_OK = "```mermaid\nsequenceDiagram\n    participant U as Usuario\n    U->>API: GET /health/\n    API-->>U: 200\n```"


def write(repo, rel, text=""):
    f = Path(repo) / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)


def commit(repo, msg="c"):
    sh(repo, "git", "add", "-A")
    sh(repo, "git", "commit", "-q", "-m", msg)


def make_rich_repo(base, name="rich"):
    """Repo con Django (urls/models), Next (app/ y api), SQL, Prisma, deps y workflows."""
    r = Path(base) / name
    r.mkdir(parents=True)
    write(r, "manage.py", '"""CLI Django."""\n')
    write(r, "core/settings.py", "ROOT_URLCONF = 'core.urls'\n")
    write(r, "core/urls.py", "from django.urls import path, include\nurlpatterns = [\n"
          "  path('shop/', include('shop.urls')),\n  path('health/', views.health, name='health'),\n]\n")
    write(r, "shop/urls.py", "urlpatterns = [\n  path('items/<int:pk>/', views.item, name='item'),\n"
          "  re_path(r'^old/(?P<slug>\\w+)/$', views.old, name='old'),\n]\n")
    write(r, "shop/models.py", "from django.db import models\nclass Cat(models.Model):\n    name = models.CharField(max_length=10)\n"
          "class Item(models.Model):\n    title = models.CharField(max_length=50)\n"
          "    cat = models.ForeignKey('Cat', on_delete=models.CASCADE)\n    tags = models.ManyToManyField('Cat')\n")
    write(r, "web/package.json", '{"scripts":{"dev":"next dev","test":"vitest"},"dependencies":{"next":"14","stripe":"1","@sentry/nextjs":"7"}}')
    write(r, "web/app/page.tsx", "export default function P(){}")
    write(r, "web/app/blog/[slug]/page.tsx", "export default function P(){}")
    write(r, "web/app/api/users/route.ts", "export async function GET(){}\nexport async function POST(){}")
    write(r, "web/pages/about.tsx", "export default function A(){}")
    write(r, "supabase/migrations/001.sql", "create table public.orgs (id uuid primary key, name text not null);\n"
          "create table if not exists users (id uuid primary key default gen_random_uuid(), email text not null, "
          "org_id uuid references public.orgs(id), amount numeric(10,2));\nalter table users add column age integer;\n")
    write(r, "prisma/schema.prisma", "model User {\n  id Int @id\n  email String\n  posts Post[]\n}\n"
          "model Post {\n  id Int @id\n  authorId Int\n  author User @relation(fields: [authorId], references: [id])\n}\n")
    write(r, ".env.example", "STRIPE_SECRET_KEY=sk_live_REALVALUE999\nSENTRY_DSN=\n")
    write(r, ".github/workflows/ci.yml", "name: CI\non:\n  push:\n    branches: [main]\n  pull_request:\njobs:\n  test:\n    runs-on: x\n")
    sh(r, "git", "init", "-q")
    commit(r, "feat: initial commit by dev@example.com")
    write(r, "shop/views.py", "x = 1\n")
    commit(r, "feat: add views")
    return r


class V3Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.repo = make_rich_repo(self.base)
        self.out = self.base / "maps" / "rich.md"
        self.run_gen = lambda *a: gen(str(self.repo), "--output", str(self.out), "--name", "rich", *a)
        r = self.run_gen()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.text = self.out.read_text()
        self.annex = (self.base / "maps" / "rich.anexo.md").read_text()

    def test_front_matter_v3(self):
        for key in ("generator_version: 3.2", "map_format: 3", "last_commit_date:", "files_total:", "annex: rich.anexo.md"):
            self.assertIn(key, self.text)

    def test_django_and_next_routes(self):
        both = self.text + self.annex
        self.assertIn("ANY /shop/items/<int:pk>/ -> shop/urls.py (views.item, name=item)", both)
        self.assertIn("ANY /health/ -> core/urls.py", both)
        self.assertIn("/shop/old/<slug>/", both)
        self.assertIn("PAGE / -> web/app/page.tsx", both)
        self.assertIn("PAGE /blog/[slug] -> web/app/blog/[slug]/page.tsx", both)
        self.assertIn("GET /api/users -> web/app/api/users/route.ts", both)
        self.assertIn("POST /api/users -> web/app/api/users/route.ts", both)
        self.assertIn("PAGE /about -> web/pages/about.tsx", both)

    def test_tables_sql_prisma_django(self):
        both = self.text + self.annex
        self.assertIn("users(id uuid, org_id uuid", both)
        self.assertIn("FK->orgs", both)
        self.assertIn("age integer", self.annex)  # ALTER TABLE ADD COLUMN
        self.assertIn("Post(", both)
        self.assertIn("FK->User", both)
        self.assertIn("shop.Item(", both)
        self.assertIn("M2M:Cat", both)
        self.assertNotIn("class Item", both)  # nunca codigo fuente

    def test_services_env_and_secrets(self):
        self.assertIn("| Stripe |", self.text)
        self.assertIn("web/package.json: stripe", self.text)
        self.assertIn("STRIPE_SECRET_KEY", self.text)
        self.assertIn("| Sentry |", self.text)
        for leak in ("sk_live_REALVALUE999",):
            self.assertNotIn(leak, self.text + self.annex)

    def test_hot_points_and_deploy(self):
        self.assertIn("Puntos calientes", self.text)
        self.assertIn("feat: add views", self.text)
        self.assertNotIn("dev@example.com", self.text)  # sin correos
        self.assertIn("`shop/views.py` (1)", self.text)
        self.assertIn("«CI» on push(main), pull_request", self.text)
        self.assertIn("npm run dev", self.text)
        self.assertIn("python manage.py test", self.text)

    def test_no_git_omits_hot(self):
        plain = self.base / "plain"
        write(plain, "a.py", "x=1\n")
        text = gen(str(plain), "--stdout").stdout
        self.assertNotIn("Puntos calientes", text)
        self.assertIn("annex: none", text)

    def test_budgets(self):
        self.assertLessEqual(len(self.text.splitlines()), 350)
        self.assertLessEqual(len(self.annex.splitlines()), 700)
        big = self.base / "bigroutes"
        write(big, "manage.py")
        write(big, "app/urls.py", "urlpatterns = [\n" + "".join(f"  path('r{i}/', v.f{i}, name='n{i}'),\n" for i in range(900)) + "]\n")
        sh(big, "git", "init", "-q")
        commit(big)
        gen(str(big), "--output", str(self.base / "m" / "big.md"))
        self.assertLessEqual(len((self.base / "m" / "big.md").read_text().splitlines()), 350)
        self.assertLessEqual(len((self.base / "m" / "big.anexo.md").read_text().splitlines()), 700)

    def test_target_untouched(self):
        status = subprocess.run(["git", "status", "--porcelain"], cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(status.stdout, "")

    def test_list_todo_and_idempotent(self):
        r = gen("--list-todo", str(self.out))
        self.assertEqual(r.returncode, 1)
        self.assertIn("Glosario de dominio", r.stdout)
        self.run_gen()
        again = self.out.read_text()
        strip = lambda t: "\n".join(l for l in t.splitlines() if not l.startswith("generated_at"))
        self.assertEqual(strip(again), strip(self.text))  # regenerar no duplica nada
        filled = self.text
        todo_diag = gen("--list-todo", str(self.out)).stdout  # los diagramas obligatorios figuran como pendientes
        self.assertIn("Diagrama de arquitectura / flujo de datos", todo_diag)
        self.assertIn("Diagramas de secuencia", todo_diag)
        for h in re.findall(r"^## (.+)$", filled, re.M):
            body = {"Diagrama de arquitectura / flujo de datos": ARCH_OK, "Diagramas de secuencia": SEQ_OK}.get(h, "listo")
            filled = re.sub(rf"(## {re.escape(h)}\n)<!-- TODO\(agent\) -->[^\n]*", lambda m: m.group(1) + body, filled)
        r = gen("--list-todo", str(self.out))
        self.assertEqual(r.returncode, 1)  # aun quedan `# TODO(agent)` en el arbol
        self.assertIn("TODO(árbol)", r.stdout)
        self.out.write_text(filled.replace("# TODO(agent)", "# listo"))
        anx = self.base / "maps" / "rich.anexo.md"
        self.assertEqual(gen("--list-todo", str(self.out)).returncode, 1)  # el anexo tambien se reporta
        anx.write_text(anx.read_text().replace("# TODO(agent)", "# listo"))
        self.assertEqual(gen("--list-todo", str(self.out)).returncode, 0)

    def test_migrate_v2_keeps_filled(self):
        v2 = ("---\nproject: rich\npath: " + str(self.repo) + "\ngenerator_version: 2.0\n---\n\n# Mapa de contexto: rich\n\n"
              "## Propósito\nPropósito v2 rellenado.\n\n## Stack y señales\n<!-- auto:start stack -->\nviejo\n<!-- auto:end stack -->\n\n"
              "## Base de datos\n<!-- auto:start db -->\nviejo\n<!-- auto:end db -->\nNota humana sobre tablas.\n\n"
              "## Trampas conocidas\nNo tocar X.\n\n## Bot dueño\n**Bot-v2**\n")
        old = self.base / "v2.md"
        old.write_text(v2)
        self.assertEqual(gen(str(self.repo), "--output", str(old), "--name", "rich").returncode, 0)
        new = old.read_text()
        for kept in ("Propósito v2 rellenado.", "Nota humana sobre tablas.", "No tocar X.", "**Bot-v2**"):
            self.assertIn(kept, new)
        self.assertNotIn("viejo", new)
        self.assertIn("map_format: 3", new)
        for section in ("Glosario de dominio", "Dónde cambiar X", "Rutas / endpoints / páginas", "Riesgos / no tocar", "Servicios externos"):
            self.assertIn(f"## {section}", new)
        self.assertEqual(new.count("## Propósito"), 1)
        self.assertEqual(new.count("auto:start db"), 1)
        self.assertLessEqual(len(new.splitlines()), 350)
        self.assertIn("Glosario de dominio", gen("--list-todo", str(old)).stdout)

    def test_batch_annex_and_related(self):
        other = make_repo(self.base, "front")
        lst = self.base / "l.tsv"
        lst.write_text(f"rich-api\t{self.repo}\tbot-a\t\nrich-ui\t{other}\tbot-a\t\n")
        out = self.base / "bout"
        self.assertEqual(gen("--batch", str(lst), "--out-dir", str(out)).returncode, 0)
        self.assertTrue((out / "rich-api.anexo.md").exists())
        ui = (out / "rich-ui.md").read_text()
        self.assertIn("[rich-api](rich-api.md)", ui)  # vecino por mismo bot/prefijo


def mm(text):
    return f"```mermaid\n{text}\n```\n"


def light_errors(text):
    return V.light_check(text)


class DiagramTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

    def gen_map(self, repo, name="m"):
        out = self.base / "maps" / f"{name}.md"
        r = gen(str(repo), "--output", str(out), "--name", name)
        self.assertEqual(r.returncode, 0, r.stderr)
        return out, out.read_text(), (out.parent / f"{name}.anexo.md").read_text()

    # ---- erDiagram automatico
    def test_er_sanitized_ids_fk_and_m2m(self):
        repo = make_rich_repo(self.base)
        _, text, annex = self.gen_map(repo)
        self.assertIn("## Diagrama de base de datos", text)
        er = text[text.index("<!-- auto:start er -->"):text.index("<!-- auto:end er -->")]
        self.assertIn("erDiagram", er)
        self.assertIn("shop_Item", er)  # shop.Item -> shop_Item
        self.assertNotIn("shop.Item", er)
        self.assertIn('orgs ||--o{ users : "org_id"', er)  # FK de SQL
        self.assertIn('shop_Item }o--o{ shop_Cat : "tags"', er)  # M2M de Django
        self.assertIn('User ||--o{ Post : "author"', er)  # Prisma
        self.assertIn("uuid id PK", er)
        self.assertIn("auto:start er", annex)
        self.assertEqual(V.validate_light(V.extract_blocks(self.base / "maps" / "m.md")).get(0), None)
        for ent in re.findall(r"^    (\S+) (?:\{|[|}o]{2}--)", er, re.M):
            self.assertRegex(ent, r"^[A-Za-z0-9_]+$")

    def test_er_caps_entities_main_and_annex(self):
        repo = Path(self.base) / "many"
        write(repo, "manage.py")
        models = "from django.db import models\n" + "".join(
            f"class M{i}(models.Model):\n    name = models.CharField(max_length=5)\n"
            + (f"    parent = models.ForeignKey('M{i // 2}', on_delete=models.CASCADE)\n" if i else "")
            + "    a = models.IntegerField()\n    b = models.IntegerField()\n    c = models.IntegerField()\n    d = models.IntegerField()\n    e = models.IntegerField()\n"
            for i in range(90))
        write(repo, "big/models.py", models)
        sh(repo, "git", "init", "-q")
        commit(repo)
        out, text, annex = self.gen_map(repo, "many")
        count = lambda t: len(re.findall(r"^    \w+ \{$", t, re.M))
        er_main = text[text.index("<!-- auto:start er -->"):text.index("<!-- auto:end er -->")]
        er_annex = annex[annex.index("<!-- auto:start er -->"):annex.index("<!-- auto:end er -->")]
        self.assertTrue(0 < count(er_main) <= 18, count(er_main))
        self.assertTrue(18 < count(er_annex) <= 60, count(er_annex))
        self.assertLessEqual(max(len(re.findall(r"^        \w+ \w+", b, re.M)) for b in er_main.split("    }")), 6)
        self.assertLessEqual(len(text.splitlines()), 350)
        self.assertLessEqual(len(annex.splitlines()), 700)
        self.assertEqual(light_errors(MM_BLOCK.search(er_annex).group(1)), [])  # el recorte no rompe el diagrama

    def test_no_db_no_er_section(self):
        plain = Path(self.base) / "plain"
        write(plain, "index.html", "<html></html>")
        sh(plain, "git", "init", "-q")
        commit(plain)
        _, text, annex = self.gen_map(plain, "plain")
        self.assertNotIn("Diagrama de base de datos", text)
        self.assertNotIn("auto:start er", text + annex)
        self.assertNotIn("auto:start diagram", text)

    # ---- diagrama de despliegue
    def test_deploy_diagram_only_with_detected_pieces(self):
        repo = Path(self.base) / "dep"
        write(repo, "vercel.json", "{}")
        write(repo, ".github/workflows/deploy.yml", "name: Deploy\non: push\njobs:\n  d:\n    runs-on: x\n    steps:\n      - run: vercel deploy\n")
        sh(repo, "git", "init", "-q")
        commit(repo)
        _, text, _ = self.gen_map(repo, "dep")
        dd = text[text.index("<!-- auto:start deploy-diagram -->"):text.index("<!-- auto:end deploy-diagram -->")]
        self.assertIn('GH["GitHub Actions: deploy.yml"]', dd)
        self.assertIn('GH --> Vercel["Vercel"]', dd)
        self.assertLessEqual(len(re.findall(r"\[\"", dd)), 12)
        nothing = Path(self.base) / "nothing"
        write(nothing, "a.py", "x=1\n")
        sh(nothing, "git", "init", "-q")
        commit(nothing)
        _, text2, _ = self.gen_map(nothing, "nothing")
        self.assertNotIn("Diagrama de despliegue", text2)

    # ---- migracion v3.0 -> v3.2
    def test_migration_removes_old_diagram_keeps_filled(self):
        repo = make_rich_repo(self.base)
        old = self.base / "old.md"
        old.write_text(
            "---\nproject: rich\npath: " + str(repo) + "\ngenerator_version: 3.0\nmap_format: 3\n---\n\n# Mapa de contexto: rich\n\n"
            "## Propósito\nPropósito rellenado.\n\n## Flujo de datos / arquitectura\n- Texto del flujo.\n"
            + mm("flowchart LR\n    A[Web] --> B[API]\n    B --> C[DB]") + "\n"
            "## Stack y señales\n<!-- auto:start stack -->\nviejo\n<!-- auto:end stack -->\n\n"
            "## Diagrama\n<!-- auto:start diagram -->\n" + mm("graph TD\n    Root --> D0") + "<!-- auto:end diagram -->\n\n"
            "## Trampas conocidas\nNo tocar X.\n")
        for _ in range(2):  # idempotente
            self.assertEqual(gen(str(repo), "--output", str(old), "--name", "rich").returncode, 0)
            new = old.read_text()
        self.assertNotIn("auto:start diagram", new)
        self.assertNotIn("## Diagrama\n", new)
        for kept in ("Propósito rellenado.", "- Texto del flujo.", "No tocar X."):
            self.assertIn(kept, new)
        self.assertIn("generator_version: 3.2", new)
        self.assertIn("map_format: 3", new)
        sec = dict((h, s) for h, s in re.findall(r"^## (.+)\n((?:(?!^## ).*\n?)*)", new, re.M))
        self.assertIn("A[Web] --> B[API]", sec["Diagrama de arquitectura / flujo de datos"])  # mermaid trivial movido
        self.assertNotIn("mermaid", sec["Flujo de datos / arquitectura"])
        self.assertIn("TODO(agent)", sec["Diagramas de secuencia"])
        self.assertEqual(new.count("## Diagrama de arquitectura"), 1)
        self.assertEqual(new.count("auto:start er"), 1)
        out = gen("--list-todo", str(old)).stdout
        self.assertIn("Diagramas de secuencia", out)
        self.assertNotIn("Diagrama de arquitectura", out)  # ya tiene flowchart

    # ---- list-todo
    def test_list_todo_flags_missing_or_empty_diagrams(self):
        repo = make_rich_repo(self.base)
        out, text, _ = self.gen_map(repo, "rich")
        todo = gen("--list-todo", str(out)).stdout
        self.assertIn("Diagrama de arquitectura / flujo de datos", todo)
        self.assertIn("Diagramas de secuencia", todo)
        strip_todo = lambda t: re.sub(r"<!-- TODO\(agent\) -->[^\n]*", "listo", t).replace("# TODO(agent)", "# listo")
        empty = strip_todo(text).replace("## Diagrama de arquitectura / flujo de datos\nlisto", "## Diagrama de arquitectura / flujo de datos\n" + mm("flowchart LR"))
        out.write_text(empty)
        todo = gen("--list-todo", str(out)).stdout
        self.assertIn("falta un flowchart", todo)  # sin TODO pero vacio => pendiente
        self.assertIn("falta un sequenceDiagram", todo)
        ok = text
        ok = re.sub(r"(## Diagrama de arquitectura / flujo de datos\n)<!-- TODO\(agent\) -->[^\n]*", lambda m: m.group(1) + mm("flowchart LR\n    A[Web] --> B[API]\n    B --> C[DB]"), ok)
        ok = re.sub(r"(## Diagramas de secuencia\n)<!-- TODO\(agent\) -->[^\n]*", lambda m: m.group(1) + "N/A: sitio estático", ok)
        out.write_text(strip_todo(ok))
        annex = out.parent / "rich.anexo.md"
        annex.write_text(strip_todo(annex.read_text()))
        self.assertEqual(gen("--list-todo", str(out)).returncode, 0)

    # ---- validador ligero
    def test_light_accepts_good_diagrams(self):
        good = [
            "flowchart LR\n    subgraph Clientes\n        B[\"Navegador\"]\n    end\n    B -->|\"POST /api/x\"| API[\"Django (core.urls)\"]\n    API --> DB[(PostgreSQL)]",
            "erDiagram\n    a_B ||--o{ c_D : \"fk\"\n    a_B {\n        uuid id PK\n        string name\n    }\n    c_D {\n        int b FK\n    }",
            "sequenceDiagram\n    participant U as Usuario\n    participant API\n    U->>API: POST /login/\n    API-->>U: 200 token\n    loop cada 5 min\n        API->>API: sync()\n    end",
        ]
        for g in good:
            self.assertEqual(light_errors(g), [], g)

    def test_light_rejects_bad_diagrams(self):
        bad = {
            "corchete sin cerrar": "flowchart LR\n    A[Web --> B[API]",
            "comillas sin cerrar": "flowchart LR\n    A[\"Web] --> B",
            "id ilegal": "flowchart LR\n    A-B --> C",
            "end como id": "flowchart LR\n    A --> end",
            "paréntesis sin comillas": "flowchart LR\n    A[Django (core)] --> B",
            "subgraph sin end": "flowchart LR\n    subgraph X\n        A --> B",
            "primera palabra": "flowchrt LR\n    A --> B",
            "er sin etiqueta": "erDiagram\n    A ||--o{ B",
            "er tipo desconocido": "erDiagram\n    A {\n        cosa id\n    }",
            "er atributo mal formado": "erDiagram\n    A {\n        uuid\n    }",
            "er entidad sin cerrar": "erDiagram\n    A {\n        uuid id PK",
            "seq mensaje inválido": "sequenceDiagram\n    A -> B hola",
            "seq punto y coma": "sequenceDiagram\n    A->>B: hola; adios",
            "seq sin end": "sequenceDiagram\n    loop x\n        A->>B: m",
        }
        for why, text in bad.items():
            self.assertTrue(light_errors(text), why)

    def test_check_diagrams_cli_exit_codes(self):
        good, bad = self.base / "good.md", self.base / "bad.md"
        good.write_text("# t\n" + mm("flowchart LR\n    A --> B"))
        bad.write_text("# t\n" + mm("flowchart LR\n    A[x --> B") + mm("flowchart LR\n    A --> B"))
        self.assertEqual(gen("--check-diagrams", str(good), "--light").returncode, 0)
        r = gen("--check-diagrams", str(bad), "--light")
        self.assertEqual(r.returncode, 1)
        self.assertIn("bloque 1", r.stdout)
        self.assertIn("ligero", r.stdout)
        self.assertEqual(gen("--check-diagrams", str(self.base / "nope.md"), "--light").returncode, 2)
        j = subprocess.run([sys.executable, str(SCRIPTS / "validate_mermaid.py"), str(bad), "--light", "--json"], capture_output=True, text=True)
        self.assertEqual(j.returncode, 1)
        self.assertEqual([b["ok"] for b in __import__("json").loads(j.stdout)["blocks"]], [False, True])

    @unittest.skipUnless(V.find_mmdc(), "mmdc no instalado (scripts/setup_mermaid_validator.sh)")
    def test_real_mmdc_validates_and_bisects(self):
        f = self.base / "real.md"
        f.write_text("# t\n" + mm("flowchart LR\n    A --> B") + mm("erDiagram\n    A ||--o{ B : \"x\"")
                     + mm("flowchart LR\n    A[x --> B") + mm("sequenceDiagram\n    A->>B: hola"))
        r = V.validate([f])
        self.assertIn("mmdc", r["validator"])
        self.assertEqual([b["ok"] for b in r["blocks"]], [True, True, False, True])
        self.assertIn("Parse error", r["blocks"][2]["error"])
        self.assertEqual(gen("--check-diagrams", str(f)).returncode, 1)


class StructureTests(unittest.TestCase):
    """Seccion "Estructura del proyecto": arbol anotado, propositos conservados, --list-todo y deriva en --check-stale."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.repo = make_rich_repo(self.base)
        write(self.repo, "shop/README.md", "# Tienda\n\nCatálogo y pedidos de la tienda.\n")
        write(self.repo, "web/README.md", "# Web\n\nFrontend Next.js del sitio.\n")
        write(self.repo, "tests/test_x.py", "x = 1\n")
        commit(self.repo, "docs")
        self.out = self.base / "maps" / "rich.md"
        self.anx = self.out.parent / "rich.anexo.md"

    def run_gen(self, *a):
        r = gen(str(self.repo), "--output", str(self.out), "--name", "rich", *a)
        self.assertEqual(r.returncode, 0, r.stderr)
        return self.out.read_text()

    def tree(self, text):
        return re.search(r"<!-- auto:start structure -->\n```text\n(.*?)```", text, re.S).group(1)

    def test_tree_has_todo_and_auto_purposes(self):
        t = self.tree(self.run_gen())
        self.assertIn("## Estructura del proyecto", self.out.read_text())
        self.assertNotIn("Topología de carpetas", self.out.read_text())
        self.assertRegex(t, r"shop/  # Catálogo y pedidos de la tienda\.")  # README de la carpeta
        self.assertRegex(t, r"tests/  # pruebas")  # convencion conocida
        self.assertRegex(t, r"core/  # TODO\(agent\)")  # sin evidencia: nunca inventa
        self.assertIn("models.py  # TODO(agent)", t)
        self.assertIn("manage.py", t)

    def test_regenerate_keeps_purposes_adds_new_drops_removed(self):
        text = self.run_gen()
        text = text.replace("core/  # TODO(agent)", "core/  # ajustes y urls raíz de Django")
        self.out.write_text(text)
        # el anexo hereda: el proposito escrito solo en el anexo tambien se conserva
        self.anx.write_text(self.anx.read_text().replace("prisma/  # TODO(agent)", "prisma/  # esquema Prisma del backend"))
        shutil.rmtree(self.repo / "web" / "pages")
        write(self.repo, "billing/models.py", "x = 1\n")
        commit(self.repo, "billing")
        t = self.tree(self.run_gen())
        self.assertIn("core/  # ajustes y urls raíz de Django", t)
        self.assertIn("prisma/  # esquema Prisma del backend", t)
        self.assertIn("billing/  # TODO(agent)", t)
        self.assertNotIn("pages", t)
        self.assertIn("core/  # ajustes y urls raíz de Django", self.anx.read_text())  # el anexo hereda del principal
        self.assertEqual(self.run_gen().count("auto:start structure -->"), 1)

    def test_list_todo_flags_tree_and_clears(self):
        text = self.run_gen()
        r = gen("--list-todo", str(self.out))
        self.assertEqual(r.returncode, 1)
        self.assertIn("TODO(árbol): core  # TODO(agent)", r.stdout)
        self.out.write_text(text.replace("# TODO(agent)", "# ok"))
        self.anx.write_text(self.anx.read_text().replace("# TODO(agent)", "# ok"))
        todo = gen("--list-todo", str(self.out)).stdout
        self.assertNotIn("TODO(árbol", todo)
        self.assertIn("Glosario de dominio", todo)  # las demas secciones siguen pendientes
        only_annex = self.anx.read_text()  # anexo con pendientes: tambien se reporta
        self.anx.write_text(only_annex.replace("core/  # ok", "core/  # TODO(agent)"))
        self.assertIn("TODO(árbol, anexo)", gen("--list-todo", str(self.out)).stdout)

    def test_check_stale_detects_new_and_removed_dirs(self):
        self.run_gen()
        self.assertNotIn("DERIVA", gen("--check-stale", str(self.out)).stdout)
        self.assertEqual(gen("--check-stale", str(self.out)).returncode, 0)
        write(self.repo, "billing/models.py", "x = 1\n")  # sin commit: igual es deriva
        shutil.rmtree(self.repo / "prisma")
        r = gen("--check-stale", str(self.out))
        self.assertEqual(r.returncode, 1)
        self.assertIn("DERIVA", r.stdout)
        self.assertIn("+ billing", r.stdout)
        self.assertIn("- prisma", r.stdout)
        # rellenar propositos no cuenta como deriva: tras regenerar queda al dia
        self.run_gen()
        self.assertEqual(gen("--check-stale", str(self.out)).returncode, 0)

    def test_tree_fits_cap_collapsing_noise(self):
        repo = Path(self.base) / "noisy"
        for i in range(40):
            write(repo, f"migrations/{i:04d}_m.py", "")
            for j in range(3):
                write(repo, f"svc/app{i}/f{j}.py", "")
        for i in range(60):
            write(repo, f"node_modules/p{i}/index.js", "")
        for i in range(25):
            write(repo, f"pkg{i}/src/a.py", "")
        write(repo, ".gitignore", "")
        sh(repo, "git", "init", "-q")
        commit(repo, "init")
        out = self.base / "n" / "noisy.md"
        self.assertEqual(gen(str(repo), "--output", str(out), "--name", "noisy").returncode, 0)
        text = out.read_text()
        t = self.tree(text)
        self.assertLessEqual(len(t.splitlines()), 70)
        self.assertNotIn("node_modules", text.split("## Estructura del proyecto")[1].split("## Dominios")[0])
        self.assertLessEqual(len(text.splitlines()), 350)
        deep = (out.parent / "noisy.anexo.md").read_text()
        self.assertIn("migrations/ (40 archivos)  # migraciones de BD", deep)  # migraciones colapsadas, no 40 lineas
        self.assertLessEqual(len(deep.splitlines()), 700)
        capped = gen(str(repo), "--stdout", "--tree-lines", "30").stdout
        self.assertLessEqual(len(self.tree(capped).splitlines()), 30)

    def test_structure_diagram_passes_light_validator(self):
        text = self.run_gen()
        self.assertIn("auto:start structure-diagram", text)
        sec = re.search(r"<!-- auto:start structure-diagram -->\n```mermaid\n(.*?)```", text, re.S).group(1)
        self.assertTrue(sec.startswith("flowchart TB"))
        self.assertIn("shop — Catálogo y pedidos de la tienda.", sec)
        self.assertLessEqual(len(re.findall(r'\["', sec)), 20)
        self.assertEqual(light_errors(sec), [])
        self.assertEqual(gen("--check-diagrams", str(self.out), "--light").returncode, 0)

    def test_structure_diagram_omitted_when_nothing_to_say(self):
        repo = make_repo(self.base, "plain")
        out = self.base / "p" / "plain.md"
        gen(str(repo), "--output", str(out), "--name", "plain")
        self.assertNotIn("structure-diagram", out.read_text())  # sin propositos conocidos: no aporta


    def test_many_django_apps_show_key_files_not_bare_counts(self):
        repo = Path(self.base) / "dj"
        for i in range(15):
            for f in ("models.py", "urls.py", "admin.py", "forms.py", "utils.py", "apps.py"):
                write(repo, f"app{i}/{f}", "")
            for j in range(12):
                write(repo, f"app{i}/views/v{j}.py", "")
                write(repo, f"app{i}/templates/t{j}.html", "")
        for i in range(300):
            write(repo, f"static/a{i}.png", "")
        write(repo, "manage.py", "")
        sh(repo, "git", "init", "-q")
        commit(repo, "init")
        out = self.base / "d" / "dj.md"
        self.assertEqual(gen(str(repo), "--output", str(out), "--name", "dj").returncode, 0)
        t = self.tree(out.read_text())
        self.assertLessEqual(len(t.splitlines()), 70)
        chunks = re.split(r"(?m)^(?=[├└]── )", t)  # un bloque por entrada de 1.er nivel (con sus hijos)
        for i in range(15):  # cada app lista sus claves (expandida o inline), nunca solo `appN/ (N archivos)`
            blk = next(c for c in chunks if c.startswith(("├── ", "└── ")) and f"app{i}/" in c.splitlines()[0])
            self.assertIn("models.py", blk)
        self.assertIn("urls.py", t)
        self.assertIn("views/", t)
        self.assertIn("static/ (300 archivos)  # archivos estáticos", t)  # ruidosa: solo conteo
        self.assertEqual(gen("--check-stale", str(out)).returncode, 0)  # el formato con claves no rompe la deriva


MM_BLOCK = re.compile(r"```mermaid\n(.*?)```", re.S)


if __name__ == "__main__":
    unittest.main()
