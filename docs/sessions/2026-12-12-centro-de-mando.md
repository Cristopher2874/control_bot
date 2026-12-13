# 2026-12-12: Centro de mando de hábitos, diario y metas

- **Rama:** master
- **Fase:** replaneación (fases 6 a 13)

## Objetivo

Revisar el plan anterior y reorientar el proyecto hacia un centro de mando personal de uso diario: Telegram en el celular, una página en casa, el diario guardado en Obsidian por Claude.

## Qué se hizo

- Exploración:
  - **Reutilizable:** config, perfiles y `OllamaProvider` (que ya acepta `format`); de `legacy/`, `telegram_markdown`, la redacción de secretos y `prompt_claude_desktop` (pyautogui); de `video-edit-tool`, whisper.cpp con tres modelos ya medidos.
  - **Vault SecondBrain:** las dailies no tienen frontmatter; las escribe la skill nocturna `second-brain-vault`.
- Diseño en [plan.md](../plan.md): núcleo con módulos enchufables (rueda con rayos), eventos en JSONL, Claude como asistente intercambiable.
- ADRs [0007](../decisions/0007-nucleo-con-modulos-enchufables.md), [0008](../decisions/0008-eventos-en-jsonl-y-claude-escribe-el-vault.md) y [0009](../decisions/0009-claude-como-asistente-intercambiable.md). Los ADRs 0004 y 0006 quedan reemplazados (0006, parcialmente).
- Roadmap y tareas T6.1–T13.1. Fases 2 a 5 en pausa.
- Nuevo modo de trabajo en `AGENTS.md`: implementación directa y explicación en `docs/learn/<ID>.md`.

## Decisiones

- Prioridad: centro de mando antes que computer use.
- Python no escribe en Obsidian; Claude Desktop lo hace al cerrar el día, controlado con pyautogui. Para leer respuestas (agenda), el mismo adaptador baja al final del chat y usa el botón de copiar. **Sin `claude -p`**: depende del plan de Claude Code. Dexter (modelo local de visión y acción) queda como última opción si la GUI es demasiado frágil.
- Los datos de este flujo pueden pasar por Claude (excepción a ADR-0003).
- Hábitos genéricos de sí o no: 3 comidas (automático), dormir antes de las 22, gym, lectura, escritura en francés, bloque de estudio y bloque personal.
- Todo en inglés. El día se cierra en la noche; si se olvida, alerta con opciones (cerrar, en 1 h, mañana).
- La página solo en casa por ahora; Tailscale al final.
- Estilo de la página: el de Steelman Labs (fondo `#0e0e0e`, Lora, columna de 680 px).

## Problemas y aprendizajes

- La telaraña era una buena intuición, pero la imagen correcta es una rueda con rayos: los módulos no se conectan entre sí, solo al centro.
- Se prefirió la GUI sobre `claude -p` porque el flujo ya existe en Claude Desktop y no depende del plan.

## Prompt para preparar las metas

Pegarlo en un chat nuevo de Claude Desktop, con el conector de Obsidian activo, antes de T11.1:

```text
I want to turn some of my Obsidian notes into tracked goals for my habits dashboard. Use the Obsidian MCP on my SecondBrain vault. Always read a note before editing it, and never rewrite or reorder existing content.

1. List every note in Projects/ (including subfolders) with a one-line summary of each.
2. Interview me: ask which ones are real goals I want to track, and whether there are goals that have no note yet. Ask one question at a time.
3. For each goal I confirm, propose this structure and show me the exact changes before applying them:
   - Frontmatter (add it at the very top, or add only the missing keys if it already exists):
     type: goal
     status: active        # active | paused | done
     area: <area name, matching a note in Areas/ if one exists>
     target_date: YYYY-MM-DD   # ask me; leave empty if I have none
   - A "## Milestones" section with 3 to 8 concrete, checkable milestones as "- [ ] ..." lines. Help me make them specific and verifiable (something I can clearly say is done or not). If the note already has tasks that are really milestones, propose moving them, but do not move anything without my approval.
   - A "## Log" section at the end if it does not exist (leave existing Log sections as they are).
4. For new goals, create Projects/<Goal name>.md with the same structure plus a short "## Why" section written from my answers.
5. Apply changes only after I say yes, note by note. At the end, give me a table: goal, note path, number of milestones, how many are already done.

Write everything in English. Do not touch Daily/ notes or any note I did not confirm.
```

## Pendiente

- [ ] Empezar T6.1.
- [ ] Preparar las metas con el prompt de arriba (antes de T11.1). En curso: el usuario ya está trabajando en ellas en Claude Desktop.
- [ ] Dejar la PC sin bloqueo ni suspensión para el adaptador GUI (antes de T8.1).
