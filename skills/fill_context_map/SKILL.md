---
name: fill_context_map
description: Genera el mapa de contexto v3.2 (principal + anexo) con el script, rellena las secciones TODO(agent) y los propósitos del árbol "Estructura del proyecto", y dibuja los diagramas Mermaid obligatorios (arquitectura y secuencia) con nombres reales; termina validándolos con validate_mermaid.py. Solo lectura sobre el repo.
---

# `fill_context_map`

## Parámetros
- `repo` (requerido): ruta del proyecto. `name`, `owner` (opcionales). `output`: por defecto `$CONTEXT_MAPS_DIR/<name>.md` (el anexo queda al lado como `<name>.anexo.md`).

## Pasos
1. Genera/actualiza (no escribe en el repo; conserva lo ya rellenado y añade secciones v3 faltantes):
   `python3 $CONTEXT_FORGE_HOME/scripts/generate_context_map.py <repo> --output <output> --name <name> --owner <owner>`
2. Mira qué falta: `python3 $CONTEXT_FORGE_HOME/scripts/generate_context_map.py --list-todo <output>`.
3. Lee SOLO lo necesario, en este orden y parando cuando tengas la respuesta:
   1. El **mapa principal** y, si hace falta, el **anexo** (rutas, tablas, índice de archivos ya extraídos: no los re-explores en el código).
   2. `README*`, configs (package.json, pyproject, vercel.json, render.yaml, docker-compose, supabase/config.toml...), entrypoints (main/app/manage.py, urls raíz, layout raíz).
   3. Nunca `.env`, `*.pem`, `*.key`, `service-account*`, `.secrets/`. No recorras todo el código ni abras los "10 archivos más grandes".
4. Reemplaza cada `<!-- TODO(agent) -->` (déjalo fuera de los bloques `auto:`). Frases cortas, solo metadatos, nada de código fuente ni valores de secretos:
   - **Estructura del proyecto** (árbol dentro del bloque `auto:structure`, ver paso 4b): rellena CADA `# TODO(agent)`.
   - **Propósito**: 1-2 frases (qué hace, para quién).
   - **Flujo de datos / arquitectura**: 3-8 líneas de TEXTO (entrada -> proceso -> almacenamiento -> consumidor). El dibujo va en las dos secciones de diagramas (paso 5).
   - **Responsabilidad de cada dominio**: una línea por carpeta importante (responsabilidad + entrypoint).
   - **Glosario de dominio**: 5-15 entradas `término: significado` con el vocabulario propio (nombres de modelos/estados/roles).
     Bueno: `- Participant: creador inscrito en una campaña; tiene estado y oferta (agency.Participant).`
     Malo: `- User: un usuario.` (obvio, no ayuda).
   - **Dónde cambiar X**: 4-8 recetas concretas del proyecto: acción -> archivos a tocar, en orden.
     Bueno: `- Agregar un endpoint -> ruta en agency/urls.py + vista en agency/views/<tema>.py + test en agency/tests/ + (si es HTMX) template en agency/templates/.`
     Bueno: `- Agregar una tabla -> modelo en <app>/models.py + python manage.py makemigrations + registrar en admin.py + actualizar serializers/tests.`
     Malo: `- Cambiar código -> editar el código.`
   - **Despliegue**, **Convenciones**, **Trampas conocidas**, **Riesgos / no tocar**, **Bot dueño**: lo no obvio, con rutas.
   - **Mapas relacionados**: enlaces `[nombre](nombre.md)` a otros mapas de `$CONTEXT_MAPS_DIR` (usa los "Sugeridos" del bloque auto como punto de partida; confirma o descarta).
4b. **Rellena el árbol "Estructura del proyecto"** (recórrelo línea por línea, sin saltarte ninguna). Cada línea del bloque ```` ```text ```` termina en `  # <propósito>`; las pendientes dicen `  # TODO(agent)`. Cámbialo por un propósito de 3-8 palabras sacado de evidencia (README de la carpeta, `package.json`, configs, el entrypoint/`urls.py`/`models.py`), no de adivinar. Si de verdad no lo sabes tras mirar esas fuentes, déjalo en `TODO(agent)` y dilo en tu reporte.
   Bueno: `agency/models.py  # modelos de campañas, pagos y creadores` · `src/app/api/v1/[...path]/route.ts  # proxy al backend FastAPI` · `supabase/migrations/ (84 archivos)  # esquema SQL versionado`.
   Malo: `utils/  # utilidades` (obvio) · `src/  # código fuente` (no dice nada) · un propósito inventado sin haber abierto nada.
   - Edita SOLO el texto tras `# ` de cada línea: no cambies rutas, ramas del árbol ni los marcadores `… (+N archivos)` (el generador los reconstruye y haría match por ruta).
   - Con los propósitos del árbol principal basta: al regenerar (paso 7) **el árbol del anexo hereda los mismos propósitos por ruta**. Lo que sea solo del anexo (carpetas más profundas), rellénalo en el anexo con el mismo criterio.
   - Verifica con `--list-todo <output>`: no debe quedar ninguna línea `TODO(árbol)` (principal ni anexo).
   - El bloque `auto:structure-diagram` (Mermaid de carpetas con propósitos) se regenera solo con tus propósitos: no lo edites.
5. **Dibuja los diagramas OBLIGATORIOS** (`--list-todo` los marca pendientes mientras falten o estén vacíos). Usa nombres reales: archivos, módulos, endpoints, tablas y servicios que ya aparecen en el mapa (rutas, BD, "Servicios externos") o que leíste en los entrypoints; no inventes nada.
   - **Diagrama de arquitectura / flujo de datos**: un `flowchart` (máx ~25 nodos) con: clientes (navegador, app móvil, cliente MCP...), la app y sus módulos principales, APIs, servicios internos, bases de datos, colas/cron/jobs, integraciones externas (las de "Servicios externos") y autenticación. Agrupa con `subgraph`. Usa `LR` si es ancho y poco profundo, `TB` si tiene muchas capas.
   - **Diagramas de secuencia**: 1-2 `sequenceDiagram` (máx ~15 mensajes cada uno) de flujos clave reales: login/auth, la petición principal, sync/job, pago, webhook. Mensajes con endpoints/funciones/tablas reales (`POST /api/v1/x`, `tasks.sync_orders()`). Si de verdad no aplica (sitio estático, sin lógica): una sola línea `N/A: <razón>`.
   - No toques los diagramas de arquitectura/secuencia/ER salvo que se rompan al regenerar (valídalos al final).
   - Los bloques `auto:` de **ER** (`Diagrama de base de datos`) y **despliegue** los genera el script: no los edites.
   - Si ya hay un diagrama dentro de "Flujo de datos / arquitectura", muévelo a su sección.
6. **Buenas prácticas de Mermaid** (los errores típicos que rompen el render):
   - IDs simples, sin espacios ni puntos ni guiones: `API`, `AgencyViews`, `Db_main`. El texto bonito va en la etiqueta: `API["agency/views"]`.
   - Etiquetas **entre comillas** si llevan paréntesis, corchetes, `/`, `:`, `<`, `&` u otros símbolos: `A["POST /api/x (JSON)"]`. Una etiqueta sin comillas con `(` rompe el diagrama.
   - No uses palabras reservadas como id: `end` (en minúscula), `graph`, `subgraph`, `class`, `style`, `click`. Con `O`/`x` pegados a una flecha (`A---oB`) Mermaid los lee como terminadores: deja espacios.
   - `subgraph` siempre con título y su `end`: `subgraph Backend["Django"]` ... `end`.
   - Etiquetas de arista con `-->|"texto"|`. En `sequenceDiagram` no pongas `;` en el texto del mensaje (usa coma) y declara participantes con `participant API as agency.views` (id sin espacios, alias para el nombre largo).
   - Dirección: `flowchart LR` (horizontal) para pocos niveles; `flowchart TB` para muchas capas.
   Ejemplo de `flowchart` correcto:
   ```mermaid
   flowchart LR
       subgraph Clientes
           B["Navegador"]
           M["Cliente MCP"]
       end
       subgraph App["Django: SapphireStudios"]
           V["agency/views"]
           T["Celery: agency/tasks.py"]
       end
       B -->|"HTMX"| V
       M -->|"OAuth + MCP"| G["ai_gateway/"]
       V --> DB[("PostgreSQL")]
       V -->|"encola"| T
       T --> S3["S3 / CloudFront"]
   ```
   Ejemplo de `sequenceDiagram` correcto:
   ```mermaid
   sequenceDiagram
       participant U as Creador
       participant V as agency.views
       participant DB as PostgreSQL
       U->>V: POST /creator/submit/
       V->>DB: INSERT agency_submission
       V-->>U: 302 /creator/dashboard/
   ```
7. Regenera para reequilibrar el presupuesto (`generate_context_map.py <repo> --output <output> ...`; conserva todo lo rellenado y recorta solo lo auto) y verifica: `--list-todo <output>` sin pendientes (exit 0; incluye las líneas `# TODO(agent)` del árbol) y `wc -l <output>` <= 350 (anexo <= 700). Si pasa de 350, acorta lo escrito a mano (el árbol conserva sus ~50 líneas mínimas).
8. **Paso final OBLIGATORIO: valida los diagramas** y corrige hasta exit 0:
   `python3 $CONTEXT_FORGE_HOME/scripts/validate_mermaid.py <output>` (valida también el anexo; usa mmdc real si está instalado, si no el validador ligero y lo dice). Si falla, el mensaje da n.º de bloque, línea y error: arregla ese bloque y repite. Instalar el validador real una vez: `bash $CONTEXT_FORGE_HOME/scripts/setup_mermaid_validator.sh`.

## Reglas
- Solo lectura sobre el repo; escribe únicamente en `output`.
- Solo metadatos: nada de código fuente ni valores de secretos.
- Regenerar después con el script conserva lo que rellenaste.
- Un mapa con diagramas sin validar (exit != 0) no está terminado.
