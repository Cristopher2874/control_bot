# ADR-0009: Claude como asistente intercambiable

- **Estado:** Aceptado
- **Fecha:** 2026-12-12
- **Sesión:** [2026-12-12 centro de mando](../sessions/2026-12-12-centro-de-mando.md)

## Contexto

Escribir el diario, actualizar metas y reacomodar la agenda requieren un modelo capaz y conectado a Obsidian, Todoist y Calendar. Claude ya tiene ese ecosistema (skills `second-brain-vault` y `agenda-and-tasks`, conectores). Los modelos locales en mi CPU no alcanzan hoy para eso. ADR-0003 dice que lo privado no sale de la máquina.

## Decisión

- Un puerto `Assistant` con el método `send(prompt) -> AssistantResult`. El kernel y los módulos solo conocen el puerto.
- Adaptador inicial: **`claude_desktop_gui`**. Con `pyautogui` y `pyperclip` abre Claude Desktop, inicia un chat nuevo, pega el prompt y da Enter, como hacía `prompt_claude_desktop` en `legacy/`. No recibe respuesta.
- Adaptador posterior: **`claude_cli`** (`claude -p`). Devuelve la respuesta y funciona con la pantalla bloqueada. Se agrega cuando un flujo necesite respuesta (agenda, fase 12).
- Para este flujo se acepta que los datos de hábitos y diario pasen por Claude. Es una **excepción a ADR-0003 limitada a este flujo**; el resto del harness sigue su política.

## Alternativas consideradas

- **Solo modelos locales:** no tienen la capacidad ni los conectores hoy.
- **`claude -p` desde el inicio:** necesita configurar el MCP de Obsidian y las skills en Claude Code. Queda como segundo adaptador.
- **API de Anthropic directa:** habría que reimplementar los conectores y las skills.

## Consecuencias

- Cambiar de proveedor es escribir otro adaptador y cambiar `assistant:` en la config.
- El adaptador GUI exige la PC encendida, desbloqueada y sin otras ventanas que roben el foco. Lo asumo.
- Como el adaptador GUI no confirma, cada prompt se guarda en `.harness/outbox/` y el bot dice "sent", no "written".
- Reemplaza parcialmente a ADR-0006: los canales principales pasan a ser Telegram y la web. La CLI queda para probar y depurar.
