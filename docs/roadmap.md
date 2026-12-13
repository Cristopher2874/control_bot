# Roadmap

Cada fase deja algo que ya se puede usar. Marca las casillas al avanzar y enlaza la bitácora de la sesión donde se cerró. El trabajo concreto de cada fase está en [tasks/](tasks/README.md); el diseño, en [plan.md](plan.md).

**Rumbo actual (2026-12-12):** centro de mando de hábitos, diario y metas, fases 6 a 13. Las fases 2 a 5 del plan anterior quedan en pausa: computer use, chat y memoria volverán como módulos del mismo núcleo ([ADR-0007](decisions/0007-nucleo-con-modulos-enchufables.md)).

| Fase | Tareas | Estado | Sesión de cierre |
|---|---|---|---|
| 1. Base | T1.1–T1.2 | Hecha (T1.3 y T1.4 absorbidas, ver abajo) | |
| **6. Núcleo modular** | T6.1–T6.2 | Hecha | [2026-12-12](sessions/2026-12-12-centro-de-mando.md) |
| **7. Telegram** | T7.1–T7.2 | Hecha | [2026-12-12](sessions/2026-12-12-centro-de-mando.md) |
| **8. Cierre del día** | T8.1–T8.2 | Hecha | [2026-12-12](sessions/2026-12-12-centro-de-mando.md) |
| **9. Página** | T9.1–T9.2 | Hecha | [2026-12-12](sessions/2026-12-12-centro-de-mando.md) |
| **10. Voz e intérprete** | T10.1–T10.2 | Hecha | 2026-12-13 |
| **11. Metas** | T11.1 | Hecha | 2026-12-13 |
| **12. Agenda que se ajusta** | T12.1 (T12.2 descartada) | Hecha | 2026-12-13 |
| **13. Acceso remoto** | T13.1 | Pendiente | |
| 2. Agent loop + computer use | T2.1–T2.4 | En pausa | |
| 3. Política de privacidad | T3.1–T3.2 | En pausa | |
| 4. Chat con memoria | T4.1–T4.2 | En pausa | |
| 5. Telegram + cola de jobs | T5.1–T5.3 | En pausa (T5.2 reemplazada por T7.1) | |
| Continuo. Evals en el lab | TE.1–TE.2 | En pausa | |

## Fase 1: base

- [x] Workspace de uv, código viejo en `legacy/`, ruff, pytest y pyright (T1.1)
- [x] `core`, config, perfiles y proveedor Ollama (T1.2)
- T1.3 (telemetría y `harness chat`): la telemetría se absorbe en T6.1; el chat con Ollama queda fuera.
- T1.4 (contrato de capabilities y lab): reemplazado por el contrato de módulos de T6.1.

## Fase 6: núcleo modular

- [x] Kernel: contrato `Module`, eventos, registro JSONL, días, bus, config de módulos, trazas
- [x] Módulo `tracker` con hábitos genéricos en `config/habits.yaml` y la CLI

**Terminado cuando:** `uv run harness check gym yes` guarda un evento y `uv run harness today` muestra los hábitos del día.

## Fase 7: Telegram

- [ ] Canal de Telegram con allowlist de un solo `chat_id` y botones que aporta cada módulo
- [ ] Módulo `journal`: despertar, comidas, ideas, ánimo y notas

**Terminado cuando:** registro un día completo desde el celular.

## Fase 8: cierre del día

- [ ] Cierre obligatorio: preguntas pendientes, resumen y prompt a Claude Desktop por el puerto `Assistant`
- [ ] Recordatorios a su hora, alerta de cierre con opciones (cerrar, en 1 h, mañana) y revisión del domingo

**Terminado cuando:** cierro el día desde Telegram y la daily aparece en Obsidian con su frontmatter.

## Fase 9: página

- [ ] API FastAPI que monta las rutas de cada módulo
- [ ] Front React + TS + Tailwind + shadcn con Today y Heatmap

**Terminado cuando:** abro `http://127.0.0.1:8765` en casa y veo hoy y el heatmap.

## Fase 10: voz e intérprete

- [x] Notas de voz con whisper.cpp
- [x] Texto libre con reglas → Ollama, validado contra el esquema

**Terminado cuando:** una nota de voz desde el gym queda registrada como el evento correcto.

## Fase 11: metas

- [x] Lectura de metas (`type: goal`) del vault, % de hitos y página Goals

**Terminado cuando:** la página muestra el avance real de mis metas.

## Fase 12: agenda que se ajusta

- [x] El adaptador de Claude Desktop lee la respuesta (copiar del chat); módulo `agenda` que reacciona a eventos
- ~~Todoist y Calendar en Today~~: descartada por ahora. El harness solo registra, y el acceso a servicios externos pasa por Claude (ver T12.2).

**Terminado cuando:** "no gym" produce un mensaje con la agenda reacomodada.

## Fase 13: acceso remoto

- [ ] Tailscale para abrir la página desde el celular fuera de casa

**Terminado cuando:** veo la página desde el celular con datos móviles, sin exponerla a internet.
