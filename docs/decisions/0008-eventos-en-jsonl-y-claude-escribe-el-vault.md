# ADR-0008: Eventos en JSONL; Claude escribe el vault

- **Estado:** Aceptado
- **Fecha:** 2026-12-12
- **Sesión:** [2026-12-12 centro de mando](../sessions/2026-12-12-centro-de-mando.md)

## Contexto

Registro muchas cosas durante el día (comidas, ideas, ánimo, hábitos) y la respuesta tiene que ser instantánea. Al final, todo debe quedar en mi vault de Obsidian (SecondBrain) sin dañar mis notas. Claude ya tiene una skill (`second-brain-vault`) y el MCP de Obsidian para escribir mis dailies con contexto. Reescribir esa edición en Python (frontmatter, cuerpo intacto, conflictos con OneDrive) es trabajo duplicado.

## Decisión

- Cada registro es un **evento** que se agrega como una línea a `.harness/days/AAAA-MM-DD.jsonl`. Esa es la fuente de datos del tracker y de la página.
- El estado de cada día (abierto, pospuesto, cerrado) vive en `.harness/days/state.json`.
- **Python nunca escribe en el vault.** Al cerrar el día, el kernel arma un resumen y Claude lo escribe en `Daily/AAAA-MM-DD.md` (cuerpo y frontmatter). Las metas también se editan desde Claude.
- Python sí **lee** el vault cuando hace falta (metas, fase 11).

## Alternativas consideradas

- **Python escribe frontmatter y casillas directo:** requiere escritura atómica, control de cambios concurrentes y `ruamel.yaml`. Es frágil y duplica lo que Claude ya hace.
- **SQLite:** no hace falta para unos cientos de eventos por mes. Un JSONL por día se lee fácil, se respalda con OneDrive y se inspecciona a mano.
- **Escribir en el vault con cada mensaje vía Claude:** decenas de invocaciones al día, lentas y dependientes de que Claude esté disponible.

## Consecuencias

- Registrar no depende de Claude: si Claude falla, el día sigue guardado y se puede cerrar después.
- Hay dos lugares con datos: el JSONL (detalle, fuente de la página) y la daily (narrativa y resumen). El JSONL manda; la daily es la versión humana.
- `ruamel.yaml` deja de ser necesaria.
- Un día cerrado se marca en `state.json` y ya no acepta eventos desde el bot.
