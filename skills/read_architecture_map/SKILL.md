---
name: read_architecture_map
description: Lee primero el mapa de contexto v3 del proyecto (principal; el anexo solo si hace falta) y verifica si está viejo antes de leer código.
---

# `read_architecture_map`

## Cuándo
Al inicio de cualquier tarea, ANTES de leer código o mandar trabajo a un CLI.

## Pasos
1. Busca el mapa en este orden:
   1. `$CONTEXT_MAPS_DIR/<proyecto>.md` (carpeta compartida de mapas)
   2. `context-map.md` en la raíz del repo (o `ARCHITECTURE.md`)
2. Si no existe, genéralo con la skill `fill_context_map` (o `generate_context_map.py --output ...`).
3. Corre `python3 $CONTEXT_FORGE_HOME/scripts/generate_context_map.py --check-stale <MAPA>`.
   - exit 0: al día, úsalo.
   - exit 1: viejo; **úsalo igual** pero verifica solo las zonas listadas como cambiadas (carpetas/configs/rutas/modelos). Si dice `Estructura: DERIVA`, las carpetas/archivos `+ nuevas` y `- desaparecidas` que lista no están (o ya no existen) en el árbol: no te fíes del árbol para ellas.
   - exit 2: error; trátalo como sin mapa.
4. **Lee el mapa principal entero** (<= 350 líneas). **Mira primero el `Diagrama de arquitectura / flujo de datos`** (qué piezas hay y cómo se hablan) y, si tu tarea toca un flujo, los `Diagramas de secuencia` y el `Diagrama de base de datos` (ER). **Después lee "Estructura del proyecto"**: es un árbol anotado (`ruta  # para qué sirve`) que te dice a qué carpeta/archivo ir sin leer todo (`# TODO(agent)` = aún sin propósito: no lo des por sabido). Luego: propósito, flujo, stack, rutas (resumen), tablas (resumen), servicios, comandos/pruebas, despliegue, puntos calientes, "Dónde cambiar X", glosario, riesgos y trampas.
5. **Abre el anexo (`<proyecto>.anexo.md`, enlazado en el principal) solo si hace falta**: lista completa de rutas, tablas con todas las columnas, ER completo (hasta ~60 entidades), índice de archivos (top 40), árbol de estructura más profundo (hasta 4 niveles), variables de entorno completas. Búscalo con grep en vez de leerlo entero si buscas un dato.
6. Si ves secciones `TODO(agent)` que necesitas, usa `--list-todo <MAPA>` y sugiere/ejecuta `fill_context_map`.
7. Decide qué subcarpeta inspeccionar con `scan_domain_context`.

## Reglas
- No edites código basándote solo en el mapa.
- No leas enteros los archivos listados como "más grandes"; usa `scan_domain_context` o rangos de líneas.
