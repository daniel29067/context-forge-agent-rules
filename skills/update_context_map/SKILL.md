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
2. `python3 $CONTEXT_FORGE_HOME/scripts/generate_context_map.py --check-stale <MAPA>` (0 = al día, 1 = viejo, 2 = error). Lee qué carpetas/configs/rutas/modelos cambiaron. Si imprime `Estructura: DERIVA (... nuevas, ... desaparecidas)`, el árbol "Estructura del proyecto" está viejo aunque el commit no cambie: sigue el paso 3b.
3. Regenera lo auto (conserva lo rellenado; migra mapas v2/v3.0 añadiendo las secciones nuevas con `TODO(agent)` y retirando el viejo diagrama de carpetas):
   - mapa externo: `generate_context_map.py <repo> --output $CONTEXT_MAPS_DIR/<proyecto>.md --name <proyecto> --owner <bot>`
   - mapa en repo: `generate_context_map.py <repo>`
3b. **Deriva de estructura**: tras regenerar, las rutas ya conocidas conservan su propósito; las carpetas/archivos NUEVOS salen con `# TODO(agent)` y las desaparecidas se descartan solas. Rellena SOLO las líneas nuevas (`--list-todo <MAPA>` las lista como `TODO(árbol)`), con 3-8 palabras sacadas de README/configs/entrypoints (ver `fill_context_map`, paso 4b). No reescribas los propósitos que ya estaban. Si algo se movió, el propósito viejo no se hereda: reescríbelo en la ruta nueva. Valida el Mermaid (`validate_mermaid.py`) y que `--list-todo` no marque el árbol.
4. Actualiza **a mano solo lo afectado**, fuera de los bloques `auto:`: Propósito, Flujo de datos, Responsabilidad de dominios, Glosario, "Dónde cambiar X", Despliegue, Convenciones, Trampas, Riesgos, Mapas relacionados, Bot dueño. Si quedan `TODO(agent)` (`--list-todo <MAPA>`) y sabes la respuesta, rellénalos (ver `fill_context_map`). `--list-todo` también marca diagramas obligatorios que falten o estén vacíos.
5. **Diagramas**: si el job cambió rutas, tablas/modelos, integraciones externas, jobs/colas, auth o un flujo clave, actualiza/redibuja a mano los diagramas afectados (`Diagrama de arquitectura / flujo de datos`, `Diagramas de secuencia`) con nombres reales (ver `fill_context_map`, paso 5-6). El ER y el diagrama de despliegue se regeneran solos con el paso 3. Luego valida: `python3 $CONTEXT_FORGE_HOME/scripts/validate_mermaid.py <MAPA>` y corrige hasta exit 0.
6. Verifica `wc -l` principal <= 350 y anexo <= 700, sin código fuente ni valores de variables de entorno.
7. Si trabajaste en una copia del mapa, **cópialo al directorio compartido** (`$CONTEXT_MAPS_DIR`, mapa + anexo).
8. Anota **"mapa actualizado"** (ruta del mapa + commit) en el reporte `.md` del job.

## Reglas
- Solo metadatos; nunca código fuente ni secretos.
- Si el mapa es externo, no escribas nada en el repo por este paso.
