# ADR-0009: Claude Desktop por GUI como asistente intercambiable

- **Estado:** Aceptado
- **Fecha:** 2026-12-12
- **Sesión:** [2026-12-12 centro de mando](../sessions/2026-12-12-centro-de-mando.md)

## Contexto

Escribir el diario, actualizar metas y reacomodar la agenda requieren un modelo capaz y conectado a Obsidian, Todoist y Calendar. Claude Desktop ya tiene ese ecosistema funcionando (skills `second-brain-vault` y `agenda-and-tasks`, conectores), y es donde ya trabajo. Los modelos locales en mi CPU no alcanzan hoy para eso. ADR-0003 dice que lo privado no sale de la máquina.

## Decisión

- Un puerto `Assistant` con el método `send(prompt, expect_reply=False) -> AssistantResult(ok, text, error)`. El kernel y los módulos solo conocen el puerto.
- **Único adaptador real: `claude_desktop_gui`.** Con `pyautogui` y `pyperclip`:
  - **Enviar:** abre Claude Desktop, inicia un chat nuevo, pega el prompt y da Enter, como hacía `prompt_claude_desktop` en `legacy/`.
  - **Leer la respuesta** (cuando `expect_reply=True`): el prompt pide terminar con una marca fija (`<<END>>`). El adaptador espera, baja al final del chat, pulsa el botón de copiar de la última respuesta (por atajo o ubicándolo en pantalla con una imagen de referencia) y lee el portapapeles. Repite hasta encontrar la marca o agotar el tiempo.
- Las llamadas al adaptador van **en fila, una a la vez** (un candado), porque la pantalla es una sola.
- Adaptador de prueba: `outbox_only` (solo guarda el prompt).
- Para este flujo se acepta que los datos de hábitos y diario pasen por Claude. Es una **excepción a ADR-0003 limitada a este flujo**; el resto del harness sigue su política.

## Alternativas consideradas

- **`claude -p` (Claude Code CLI):** daría la respuesta directa y funcionaría con la pantalla bloqueada, pero depende de tener Claude Code en el plan. Si bajo de plan, el flujo se rompe. La GUI usa lo que ya funciona en Claude Desktop. Descartado.
- **Dexter (modelo local de visión y acción, Steelman Labs):** podría ejecutar acciones de GUI más robustas que coordenadas e imágenes fijas. Queda como **última opción**: un adaptador alternativo si `pyautogui` resulta demasiado frágil.
- **Solo modelos locales:** no tienen la capacidad ni los conectores hoy.
- **API de Anthropic directa:** habría que reimplementar los conectores y las skills.

## Consecuencias

- Cambiar de proveedor es escribir otro adaptador y cambiar `assistant:` en la config.
- La PC debe estar encendida, desbloqueada, con Claude Desktop instalado y sin otras ventanas que roben el foco. Lo asumo.
- Leer la respuesta es frágil (depende del diseño de la app): necesita calibración (atajos, imagen del botón, tiempos en la config) y un tiempo máximo. Si falla, el bot avisa y el prompt queda en `.harness/outbox/`.
- Las respuestas tardan (abrir la app, esperar a Claude). Los flujos que las usan corren en segundo plano y avisan por Telegram al terminar.
- Reemplaza parcialmente a ADR-0006: los canales principales pasan a ser Telegram y la web. La CLI queda para probar y depurar.
