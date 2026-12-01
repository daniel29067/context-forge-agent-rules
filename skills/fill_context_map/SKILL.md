---
name: fill_context_map
description: Genera el mapa de contexto v3 (principal + anexo) con el script y rellena las secciones TODO(agent) leyendo solo lo necesario (README, configs, entrypoints, anexo). Solo lectura sobre el repo.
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
   - **Propósito**: 1-2 frases (qué hace, para quién).
   - **Flujo de datos / arquitectura**: 3-8 líneas o un mermaid pequeño (entrada -> proceso -> almacenamiento -> consumidor).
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
5. Verifica: `--list-todo <output>` debe terminar sin pendientes (exit 0) y `wc -l <output>` <= 300 (anexo <= 500). Si pasa de 300, acorta lo escrito a mano; la topología se encoge sola al regenerar.

## Reglas
- Solo lectura sobre el repo; escribe únicamente en `output`.
- Solo metadatos: nada de código fuente ni valores de secretos.
- Regenerar después con el script conserva lo que rellenaste.
