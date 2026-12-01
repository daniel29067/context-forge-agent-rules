---
name: update_context_map
description: Paso obligatorio al terminar cada job de código - detecta si el mapa de contexto v3 quedó viejo, regenera las secciones auto, actualiza a mano solo lo afectado y copia el mapa al directorio compartido.
---

# `update_context_map`

## Cuándo
**Al terminar cada job de código** (antes de escribir el reporte final). Soporta mapas dentro del repo (`context-map.md`) o fuera (`$CONTEXT_MAPS_DIR/<proyecto>.md`, con `<proyecto>.anexo.md` al lado).

## Parámetros
- `summary_of_changes` (requerido): qué cambió estructuralmente.
- `changed_domain` (opcional): carpeta afectada.

## Pasos (al final de cada job)
1. Ubica el mapa: `$CONTEXT_MAPS_DIR/<proyecto>.md` si existe; si no, `context-map.md` del repo.
2. `python3 $CONTEXT_FORGE_HOME/scripts/generate_context_map.py --check-stale <MAPA>` (0 = al día, 1 = viejo, 2 = error). Lee qué carpetas/configs/rutas/modelos cambiaron.
3. Regenera lo auto (conserva lo rellenado; migra mapas v2 añadiendo las secciones v3 con `TODO(agent)`):
   - mapa externo: `generate_context_map.py <repo> --output $CONTEXT_MAPS_DIR/<proyecto>.md --name <proyecto> --owner <bot>`
   - mapa en repo: `generate_context_map.py <repo>`
4. Actualiza **a mano solo lo afectado**, fuera de los bloques `auto:`: Propósito, Flujo de datos, Responsabilidad de dominios, Glosario, "Dónde cambiar X", Despliegue, Convenciones, Trampas, Riesgos, Mapas relacionados, Bot dueño. Si quedan `TODO(agent)` (`--list-todo <MAPA>`) y sabes la respuesta, rellénalos (ver `fill_context_map`).
5. Verifica `wc -l` principal <= 300 y anexo <= 500, sin código fuente ni valores de variables de entorno.
6. Si trabajaste en una copia del mapa, **cópialo al directorio compartido** (`$CONTEXT_MAPS_DIR`, mapa + anexo).
7. Anota **"mapa actualizado"** (ruta del mapa + commit) en el reporte `.md` del job.

## Reglas
- Solo metadatos; nunca código fuente ni secretos.
- Si el mapa es externo, no escribas nada en el repo por este paso.
