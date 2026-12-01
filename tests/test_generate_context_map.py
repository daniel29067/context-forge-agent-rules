import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "generate_context_map.py"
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
        self.assertLessEqual(len(gen(str(big), "--stdout").stdout.splitlines()), 300)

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
        for key in ("generator_version: 3.0", "map_format: 3", "last_commit_date:", "files_total:", "annex: rich.anexo.md"):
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
        self.assertLessEqual(len(self.text.splitlines()), 300)
        self.assertLessEqual(len(self.annex.splitlines()), 500)
        big = self.base / "bigroutes"
        write(big, "manage.py")
        write(big, "app/urls.py", "urlpatterns = [\n" + "".join(f"  path('r{i}/', v.f{i}, name='n{i}'),\n" for i in range(900)) + "]\n")
        sh(big, "git", "init", "-q")
        commit(big)
        gen(str(big), "--output", str(self.base / "m" / "big.md"))
        self.assertLessEqual(len((self.base / "m" / "big.md").read_text().splitlines()), 300)
        self.assertLessEqual(len((self.base / "m" / "big.anexo.md").read_text().splitlines()), 500)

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
        for h in re.findall(r"^## (.+)$", filled, re.M):
            filled = filled.replace(f"## {h}\n<!-- TODO(agent) -->", f"## {h}\nlisto")
        self.out.write_text(filled)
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
        self.assertLessEqual(len(new.splitlines()), 300)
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


if __name__ == "__main__":
    unittest.main()
