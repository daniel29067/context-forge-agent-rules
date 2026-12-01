---
project: [nombre]
path: [ruta absoluta]
repo: [git remote origin]
owner_bot: [bot dueño]
branch: [rama]
commit: [sha corto]
last_commit_date: [AAAA-MM-DD]
files_total: [n]
generated_at: [ISO con zona]
generator_version: 3.0
map_format: 3
annex: [<proyecto>.anexo.md | none]
---

# Mapa de contexto: [nombre]

> Consulta este mapa ANTES de leer o editar código. Solo metadatos, nunca código fuente. Máximo 300 líneas.
> Detalle largo (índice de archivos, rutas y tablas completas): [<proyecto>.anexo.md] — ábrelo solo si hace falta (máx 500 líneas).
> Bloques `auto:` los regenera `scripts/generate_context_map.py`; el resto lo rellena un agente (`TODO(agent)`).

Formato v3. Secciones "auto" = bloque `auto:start X` / `auto:end X` (no editar a mano). Secciones "agente" = marca `TODO(agent)` hasta que se rellenen (skill `fill_context_map`).

## Propósito                                  <!-- agente: 1-2 frases -->
## Flujo de datos / arquitectura              <!-- agente: 3-8 líneas o mermaid pequeño -->
## Stack y señales                            <!-- auto: stack -->
## Topología de carpetas                      <!-- auto: topology (elástica: absorbe el presupuesto de líneas) -->
## Dominios (carpetas de primer nivel)        <!-- auto: domains -->
## Responsabilidad de cada dominio            <!-- agente -->
## Glosario de dominio                        <!-- agente: 5-15 entradas `término: significado` -->
## Dónde cambiar X                            <!-- agente: 4-8 recetas "agregar un endpoint -> archivos a tocar" -->
## Rutas / endpoints / páginas                <!-- auto: routes  (MÉTODO ruta -> archivo; completo en el anexo) -->
## Base de datos                              <!-- auto: db  (tabla(col tipo, ...) FK->otra; completo en el anexo) -->
## Servicios externos                         <!-- auto: services (servicio -> evidencia) -->
## Índice de archivos clave                   <!-- auto: files (top 15; 40 en el anexo) -->
## Comandos útiles                            <!-- auto: commands -->
## Pruebas y cómo correr en local             <!-- auto: run -->
## Variables de entorno (solo nombres)        <!-- auto: env -->
## Pipeline de despliegue                     <!-- auto: deploy -->
## Despliegue                                 <!-- agente: dónde/cómo, ramas, dónde viven los secretos -->
## Puntos calientes y cambios recientes       <!-- auto: hot (se omite si no hay git) -->
## Estadísticas rápidas                       <!-- auto: stats (incluye los 10 archivos más grandes: no leerlos enteros) -->
## Convenciones                               <!-- agente -->
## Trampas conocidas                          <!-- agente -->
## Riesgos / no tocar                         <!-- agente -->
## Mapas relacionados                         <!-- agente + auto: related (vecinos sugeridos) -->
## Bot dueño                                  <!-- agente (o **bot** si se pasó --owner) -->
## Diagrama                                   <!-- auto: diagram -->
## Guía para agentes                          <!-- auto: guide -->

<!-- Ejemplo de bloque rellenado por agente:

## Dónde cambiar X
- Agregar un endpoint -> `app/urls.py` (ruta) + `app/views.py` (vista) + `app/tests/test_views.py`.
- Agregar una tabla -> migración en `supabase/migrations/` + modelo/tipo + RLS + este mapa (sección Base de datos se regenera sola).

## Glosario de dominio
- Participant: creador inscrito en una campaña (`agency.Participant`).
-->
