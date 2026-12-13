# PEI Harness

Centro de mando personal en Python: hábitos, diario y metas registrados desde Telegram (texto o voz) y vistos en una página local. El núcleo es modular: cada flujo es un módulo enchufable. Claude guarda el diario en Obsidian; Ollama y whisper.cpp corren en local.

El diseño está en [docs/plan.md](docs/plan.md). El código del bot anterior está en `legacy/`, solo como referencia.

## Instalación

```powershell
uv sync
```

## Uso (al terminar la Fase 6)

```powershell
uv run harness check gym yes
```

```powershell
uv run harness today
```

## Documentación

- [Tareas](docs/tasks/README.md): punto de entrada para trabajar en el repo.
- [Plan del centro de mando](docs/plan.md)
- [Lo construido, explicado](docs/learn/README.md)
