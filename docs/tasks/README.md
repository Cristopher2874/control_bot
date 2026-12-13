# Tareas de implementación

Cada fase del [roadmap](../roadmap.md) se divide en tareas. Una tarea es como un ticket: trae todo lo necesario para implementarla sin leer el resto de la documentación. Las referencias a `architecture/` y `decisions/` están al final de cada tarea, por si hay dudas.

## Flujo de una tarea

```mermaid
flowchart LR
    P[Pendiente] --> C[En curso]
    C --> R[En revisión]
    R -- usuario corre la verificación y aprueba --> H[Hecha]
    R -- fallas --> C
```

1. El usuario abre una sesión y nombra la tarea (`T1.2`).
2. El agente lee solo ese archivo, implementa el código y los tests que pide, y la deja **En revisión** con sus notas.
3. El usuario corre los comandos de **Verificación**. Si algo falla, trae el resultado a la sesión.
4. El agente también escribe la explicación de lo construido en `docs/learn/<ID>.md`.
5. Cuando el usuario aprueba, la tarea queda **Hecha**, se hace el commit y se marca en esta tabla.

Las reglas completas están en [AGENTS.md](../../AGENTS.md).

## Índice

Rumbo actual: centro de mando, fases 6 a 13 ([plan](../plan.md)). Las fases 2 a 5 quedan en pausa.

| ID | Tarea | Depende de | Estado |
|---|---|---|---|
| **Fase 1: base** | | | |
| [T1.1](fase-1-base/T1.1-workspace-legacy-tooling.md) | Workspace, legacy y tooling | — | Hecha |
| [T1.2](fase-1-base/T1.2-core-config-proveedor.md) | Core, config y proveedor Ollama | T1.1 | Hecha |
| [T1.3](fase-1-base/T1.3-telemetria-y-cli-chat.md) | Telemetría y `harness chat` | T1.2 | Absorbida (telemetría en T6.1) |
| [T1.4](fase-1-base/T1.4-contrato-capabilities-y-lab.md) | Contrato de capabilities y lab | T1.2 | Reemplazada por T6.1 |
| **Fase 6: núcleo modular** | | | |
| [T6.1](fase-6-nucleo/T6.1-kernel-modulos-eventos.md) | Kernel: módulos, eventos y días | T1.2 | En revisión |
| [T6.2](fase-6-nucleo/T6.2-modulo-tracker-y-cli.md) | Módulo tracker y CLI | T6.1 | Pendiente |
| **Fase 7: Telegram** | | | |
| [T7.1](fase-7-telegram/T7.1-canal-telegram.md) | Canal de Telegram | T6.2 | Pendiente |
| [T7.2](fase-7-telegram/T7.2-modulo-journal.md) | Módulo journal (diario) | T7.1 | Pendiente |
| **Fase 8: cierre del día** | | | |
| [T8.1](fase-8-cierre/T8.1-cierre-del-dia-y-assistant.md) | Cierre del día y puerto Assistant | T7.2 | Pendiente |
| [T8.2](fase-8-cierre/T8.2-recordatorios-y-alerta-de-cierre.md) | Recordatorios, alerta de cierre y revisión semanal | T8.1 | Pendiente |
| **Fase 9: página** | | | |
| [T9.1](fase-9-pagina/T9.1-api-web.md) | API web con FastAPI | T8.2 | Pendiente |
| [T9.2](fase-9-pagina/T9.2-front-today-y-heatmap.md) | Front: Today y Heatmap | T9.1 | Pendiente |
| **Fase 10: voz e intérprete** | | | |
| [T10.1](fase-10-voz-interprete/T10.1-voz-con-whisper.md) | Notas de voz con whisper.cpp | T7.2 | Pendiente |
| [T10.2](fase-10-voz-interprete/T10.2-interprete-con-respaldo.md) | Intérprete de texto libre con respaldo | T10.1 | Pendiente |
| **Fase 11: metas** | | | |
| [T11.1](fase-11-metas/T11.1-modulo-goals.md) | Módulo goals | T9.2 | Pendiente |
| **Fase 12: agenda** | | | |
| [T12.1](fase-12-agenda/T12.1-respuesta-gui-y-modulo-agenda.md) | Respuesta de Claude por GUI y módulo agenda | T11.1 | Pendiente |
| [T12.2](fase-12-agenda/T12.2-todoist-y-calendar-en-today.md) | Todoist y Calendar en Today | T12.1 | Pendiente |
| **Fase 13: acceso remoto** | | | |
| [T13.1](fase-13-acceso-remoto/T13.1-tailscale.md) | Acceso remoto con Tailscale | T9.2 | Pendiente |

T10.1 solo depende de T7.2: si las notas de voz urgen, puede adelantarse a las fases 8 y 9.

### En pausa (plan anterior)

| ID | Tarea | Estado |
|---|---|---|
| [T2.1](fase-2-agente-computer-use/T2.1-agent-loop.md)–[T2.4](fase-2-agente-computer-use/T2.4-workflows-y-harness-run.md) | Agent loop y computer use | En pausa: volverá como módulo |
| [T3.1](fase-3-privacidad/T3.1-politica-y-router.md)–[T3.2](fase-3-privacidad/T3.2-clasificador-y-contaminacion.md) | Política de privacidad | En pausa |
| [T4.1](fase-4-memoria/T4.1-memoria-sqlite.md)–[T4.2](fase-4-memoria/T4.2-capability-chat.md) | Chat con memoria | En pausa |
| [T5.1](fase-5-telegram/T5.1-runtime-cola-y-eventos.md), [T5.3](fase-5-telegram/T5.3-retirar-legacy.md) | Runtime y retirar legacy | En pausa |
| [T5.2](fase-5-telegram/T5.2-adaptador-telegram.md) | Adaptador de Telegram | Reemplazada por T7.1 |
| [TE.1](continuo-evals/TE.1-runner-de-evals.md)–[TE.2](continuo-evals/TE.2-suites-iniciales.md) | Evals | En pausa |

## Backlog (sin fase todavía)

- **Capability de documentos:** rescatar de `legacy/` la conversión MD→PDF (`needle_tools._markdown_to_pdf_bytes`) y `word_tools` como capability `documents`. Se convierte en tarea cuando haya una fase para ella. Debe hacerse antes de T5.3 o antes hay que copiar esas piezas fuera de `legacy/`.
- **Adaptadores futuros:** APIs externas, hardware, MCP como driver.

## Cómo escribir una tarea nueva

- Copia la [plantilla](_template.md) dentro de la carpeta de su fase, con el nombre `T<fase>.<n>-<tema>.md`.
- **Contexto mínimo** resume lo que el agente necesita saber. Si para entender la tarea hay que leer tres documentos, la tarea está mal escrita.
- Debe ser significativa: una sesión de agente debe producir algo que se pueda verificar. Ni "renombrar una variable" ni "toda la fase" si la fase es grande.
- Los tests listados son los mínimos que prueban que funciona, no una cobertura completa.
- Agrega la fila a la tabla de arriba.
