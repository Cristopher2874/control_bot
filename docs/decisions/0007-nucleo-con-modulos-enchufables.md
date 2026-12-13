# ADR-0007: Núcleo con módulos enchufables

- **Estado:** Aceptado
- **Fecha:** 2026-12-12
- **Sesión:** [2026-12-12 centro de mando](../sessions/2026-12-12-centro-de-mando.md)

## Contexto

El proyecto cambia de rumbo: el primer uso real es un centro de mando de hábitos, diario y metas ([plan](../plan.md)). Después vendrán agenda, tareas, documentos y computer use. Cada flujo necesita lógica de backend, una API, una página en el front y botones en Telegram. Agregar o quitar un flujo no debe obligar a tocar el núcleo ni los otros flujos.

ADR-0004 definía capabilities (manifest, tools, workflows, drivers) pensadas para un agent loop. No contemplaban API, páginas ni la reacción a eventos de otros flujos.

## Decisión

Un **kernel** que solo sabe de eventos, días, mensajes y recordatorios, más **módulos** que se enchufan por config (`modules:` en `config/app.yaml`). Un módulo es una clase con métodos opcionales: `commands`, `handle`, `on_event`, `router`, `jobs`, `close_day`. Los módulos no se importan entre sí: se comunican por eventos del bus del kernel. Los proveedores externos (Claude, Ollama, Whisper, Telegram) van detrás de puertos con adaptadores elegidos en la config.

El registro de módulos es un diccionario en `harness/modules/__init__.py`. Si algún día hay módulos en paquetes externos, se pasa a entry points.

## Alternativas consideradas

- **Mantener capabilities (ADR-0004) tal cual:** sin API, páginas ni eventos. Habría que extenderlas igual, y su manifest de permisos no aporta nada a un flujo que no ejecuta acciones en la PC.
- **Módulos conectados entre sí (telaraña):** cada conexión directa ata dos módulos. Quitar uno rompería a los demás.
- **Un solo flujo de hábitos sin núcleo:** más rápido hoy, pero el segundo flujo obligaría a reescribir.
- **Entry points desde el inicio:** innecesarios mientras todos los módulos vivan en el mismo paquete.

## Consecuencias

- Agregar un flujo es crear dos carpetas (backend y página) y una línea de config.
- Computer use y chat se convierten en módulos futuros; el agent loop será una pieza que un módulo use, no el centro.
- Reemplaza a ADR-0004. El trabajo de T1.4 (contrato de capabilities y lab) queda absorbido por T6.1; el lab se retoma cuando haga falta.
- Cuesta definir bien el contrato al principio: un método mal pensado se arrastra a todos los módulos.
