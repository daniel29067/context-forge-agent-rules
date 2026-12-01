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
generator_version: 3.2
map_format: 3
annex: [<proyecto>.anexo.md | none]
---

# Mapa de contexto: [nombre]

> Consulta este mapa ANTES de leer o editar código. Solo metadatos, nunca código fuente. Máximo 350 líneas.
> Detalle largo (índice de archivos, rutas y tablas completas): [<proyecto>.anexo.md] — ábrelo solo si hace falta (máx 700 líneas).
> Bloques `auto:` los regenera `scripts/generate_context_map.py`; el resto lo rellena un agente (`TODO(agent)`).

Formato v3 (generador 3.2). Secciones "auto" = bloque `auto:start X` / `auto:end X` (no editar a mano). Secciones "agente" = marca `TODO(agent)` hasta que se rellenen (skill `fill_context_map`).

## Propósito                                  <!-- agente: 1-2 frases -->
## Flujo de datos / arquitectura              <!-- agente: 3-8 líneas de texto -->
## Diagrama de arquitectura / flujo de datos  <!-- agente, OBLIGATORIO: flowchart (<= ~25 nodos, nombres reales, subgraph) -->
## Diagramas de secuencia                     <!-- agente, OBLIGATORIO: 1-2 sequenceDiagram (<= ~15 mensajes) o `N/A: <razón>` -->
## Stack y señales                            <!-- auto: stack -->
## Estructura del proyecto                    <!-- auto: structure: árbol `text` ANOTADO (2-3 niveles + archivos clave), cada línea `ruta  # propósito` o `# TODO(agent)`; tope 70 líneas (piso 50); el árbol profundo (4 niveles) va al anexo; los propósitos se conservan por ruta al regenerar -->
## Diagrama de estructura                     <!-- auto: structure-diagram (opcional: flowchart TB de carpetas con propósito, <= ~20 nodos; se omite si no aporta o no cabe) -->
## Dominios (carpetas de primer nivel)        <!-- auto: domains -->
## Responsabilidad de cada dominio            <!-- agente -->
## Glosario de dominio                        <!-- agente: 5-15 entradas `término: significado` -->
## Dónde cambiar X                            <!-- agente: 4-8 recetas "agregar un endpoint -> archivos a tocar" -->
## Rutas / endpoints / páginas                <!-- auto: routes  (MÉTODO ruta -> archivo; completo en el anexo) -->
## Base de datos                              <!-- auto: db  (tabla(col tipo, ...) FK->otra; completo en el anexo) -->
## Diagrama de base de datos                  <!-- auto: er (erDiagram; ~18 entidades; completo ~60 en el anexo; se omite sin BD) -->
## Servicios externos                         <!-- auto: services (servicio -> evidencia) -->
## Índice de archivos clave                   <!-- auto: files (top 15; 40 en el anexo) -->
## Comandos útiles                            <!-- auto: commands -->
## Pruebas y cómo correr en local             <!-- auto: run -->
## Variables de entorno (solo nombres)        <!-- auto: env -->
## Pipeline de despliegue                     <!-- auto: deploy -->
## Diagrama de despliegue                     <!-- auto: deploy-diagram (flowchart <= 12 nodos; se omite si no hay nada que dibujar) -->
## Despliegue                                 <!-- agente: dónde/cómo, ramas, dónde viven los secretos -->
## Puntos calientes y cambios recientes       <!-- auto: hot (se omite si no hay git) -->
## Estadísticas rápidas                       <!-- auto: stats (incluye los 10 archivos más grandes: no leerlos enteros) -->
## Convenciones                               <!-- agente -->
## Trampas conocidas                          <!-- agente -->
## Riesgos / no tocar                         <!-- agente -->
## Mapas relacionados                         <!-- agente + auto: related (vecinos sugeridos) -->
## Bot dueño                                  <!-- agente (o **bot** si se pasó --owner) -->
## Guía para agentes                          <!-- auto: guide -->

<!-- Después de rellenar: `python3 scripts/validate_mermaid.py <mapa>` debe dar exit 0 (instalar mmdc: scripts/setup_mermaid_validator.sh).

Ejemplo de bloque rellenado por agente:

## Diagrama de arquitectura / flujo de datos
```mermaid
flowchart LR
    B["Navegador"] -->|"HTMX"| V["agency/views"]
    V --> DB[("PostgreSQL")]
```

## Diagramas de secuencia
```mermaid
sequenceDiagram
    participant U as Creador
    U->>V: POST /creator/submit/
```

## Dónde cambiar X
- Agregar un endpoint -> `app/urls.py` (ruta) + `app/views.py` (vista) + `app/tests/test_views.py`.
- Agregar una tabla -> migración en `supabase/migrations/` + modelo/tipo + RLS + este mapa (sección Base de datos se regenera sola).

## Estructura del proyecto (ejemplo de árbol anotado, bloque auto:structure)
```text
portal/
├── agency/  # campañas, pagos y creadores
│   ├── models.py  # modelos de campañas, pagos y creadores
│   └── migrations/ (92 archivos)  # migraciones de BD
├── ai_gateway/  # TODO(agent)   <- rellenar con 3-8 palabras sacadas de README/configs/entrypoints
└── manage.py  # CLI de administración Django
```

## Glosario de dominio
- Participant: creador inscrito en una campaña (`agency.Participant`).
-->
