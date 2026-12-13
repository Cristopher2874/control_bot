# Plan: centro de mando de hábitos, diario y metas

> Estado: aprobado (2026-12-12). Nada de esto está implementado todavía. Las tareas están en [tasks/](tasks/README.md), fases 6 a 13.

## Objetivo

Un centro de mando personal que uso todos los días desde el celular. A lo largo del día registro por Telegram (texto o voz) cuándo me levanto, mis comidas, ideas, ánimo y hábitos. En la noche cierro el día y Claude lo guarda en mi vault de Obsidian. En casa veo una página con el resumen de hoy, un heatmap de hábitos y el avance de mis metas.

**Meta final:** que la agenda se ajuste sola durante el día según lo que pasa y cómo me siento.

**Por qué cambió el rumbo:** el plan anterior (computer use, privacidad, memoria) era exploratorio y no tenía una meta concreta. Este flujo resuelve algo de mi vida diaria. Computer use, tareas de la escuela y lo demás se agregarán después como módulos del mismo núcleo ([ADR-0007](decisions/0007-nucleo-con-modulos-enchufables.md)).

## La idea en una imagen: una rueda con rayos

El centro (kernel) no sabe nada de hábitos, de Telegram ni de Claude. Solo guarda **qué pasó en el día** y reparte mensajes. Todo lo demás se enchufa a él. Los módulos no se hablan entre sí: si uno anuncia algo, el centro lo reparte a quien lo escuche.

```mermaid
flowchart TB
    IN["Entradas<br/>Telegram · página web"]
    K(("Centro<br/>el día y sus eventos"))
    TR["Tracker<br/>hábitos sí o no"]
    JO["Diario<br/>comidas, ideas, ánimo"]
    GO["Metas<br/>hitos y avance"]
    AG["Agenda<br/>se ajusta sola"]
    TA["Tareas<br/>más adelante"]
    CU["Computer use<br/>más adelante"]
    HE["Ayudantes<br/>Claude · Ollama · Whisper"]
    ME["Memoria<br/>registro del día · Obsidian"]

    IN --> K
    TR --- K
    JO --- K
    GO --- K
    AG -.- K
    TA -.- K
    CU -.- K
    K --> HE
    K --> ME

    classDef hub fill:#3C3489,stroke:#AFA9EC,color:#EEEDFE
    classDef on fill:#085041,stroke:#5DCAA5,color:#E1F5EE
    classDef off fill:#2C2C2A,stroke:#888780,color:#D3D1C7,stroke-dasharray:4 3
    class K hub
    class TR,JO,GO on
    class AG,TA,CU off
```

Línea sólida: módulo enchufado. Línea punteada: enchufe libre (se agrega después).

## Piezas

| Pieza | Dónde vive | Qué hace | Ejemplo |
|---|---|---|---|
| **Kernel** | `harness/kernel/` | Carga los módulos activos, guarda eventos, sabe qué día está abierto, reparte mensajes y eventos, corre los recordatorios | — |
| **Módulo** | `harness/modules/<nombre>/` | Un flujo completo: botones de Telegram, reglas, API y lo que aporta al cierre del día | `tracker`, `journal`, `goals`, `agenda` |
| **Puerto** | `harness/ports/` | La interfaz de algo que el kernel o un módulo necesita, sin saber quién lo hace | `Assistant`, `Transcriber`, `Interpreter`, `Notifier` |
| **Adaptador** | `harness/adapters/` | Una implementación concreta de un puerto, elegida en la config | `claude_desktop_gui`, `whisper_cpp`, `ollama_interpreter` |
| **Canal** | `apps/telegram`, `apps/web` | Traduce Telegram o HTTP a mensajes del kernel y de vuelta | — |
| **Página** | `apps/web-ui/src/modules/<nombre>/` | La vista de un módulo en el front | Today, Heatmap, Goals |

**Agregar un flujo nuevo** (por ejemplo `tasks`) son tres pasos: crear `harness/modules/tasks/`, crear `apps/web-ui/src/modules/tasks/` y agregar `tasks` a `modules:` en `config/app.yaml`.

### Contrato de un módulo

Una clase base con todo opcional. Cada módulo implementa solo lo que usa.

```python
class Module:
    name: str
    label: str
    def commands(self) -> list[Command]: ...                # botones y /comandos de Telegram
    def parse(self, text: str) -> Intent | None: ...         # reglas para texto libre
    def handle(self, intent: Intent, ctx: Ctx) -> Reply | None: ...
    def on_event(self, event: Event, ctx: Ctx) -> None: ...  # escuchar eventos de otros módulos
    def router(self) -> APIRouter | None: ...               # se monta en /api/<name>/
    def jobs(self) -> list[Job]: ...                         # recordatorios programados
    def close_day(self, day: date, ctx: Ctx) -> CloseContribution: ...  # preguntas pendientes y resumen
```

### Configuración

```yaml
# config/app.yaml
timezone: America/Mexico_City
day_starts_at: "04:00"          # un mensaje a las 02:00 cuenta para el día anterior
data_dir: .harness
modules: [tracker, journal]     # quitar uno = desaparece su botón, su API y su página
assistant: claude_desktop_gui
web: { host: 127.0.0.1, port: 8765 }
```

Secretos solo en `.env`: `HARNESS_TELEGRAM_TOKEN` y `HARNESS_TELEGRAM_CHAT_ID`.

## Datos

### Todo es un evento

```json
{"id": "a1b2…", "ts": "2026-12-12T07:10:00-06:00", "day": "2026-12-12", "module": "tracker",
 "kind": "check", "key": "gym", "value": false, "note": "stayed with friends", "source": "telegram"}
```

- **`check`**: un hábito del día, sí o no, con nota opcional. Si respondes dos veces, gana la última.
- **`log`**: algo que pasó, con su hora: `wake`, `meal`, `idea`, `mood` (1 a 5), `note`, `progress`.

Se guardan en `.harness/days/AAAA-MM-DD.jsonl`, un archivo por día al que solo se le agregan líneas ([ADR-0008](decisions/0008-eventos-en-jsonl-y-claude-escribe-el-vault.md)). Python **nunca escribe** en el vault. El estado de cada día (abierto, pospuesto, cerrado) va en `.harness/days/state.json`.

### Hábitos (genéricos, todos sí o no)

```yaml
# config/habits.yaml
habits:
  - key: meals_3
    label: 3 meals
    auto: { count_log: meal, at_least: 3 }      # se calcula solo con los registros de comida
  - key: slept_by_22
    label: Slept before 22:00
    question: Did you go to bed before 22:00 last night?
    ask: on_wake                                # se pregunta al registrar que te levantaste
  - key: gym
    label: Gym
    question: Did you go to the gym?
    ask_at: "21:00"
  - key: reading
    label: Reading
    question: Did you read today?
    ask_at: "21:30"
  - key: french_writing
    label: French writing
    question: Did you practice writing in French?
    ask_at: "21:30"
  - key: study_block
    label: Study block
    question: Did you do your study block on a topic for you?
    ask_at: "21:30"
  - key: personal_block
    label: Personal block
    question: Did you use your personal block to explore an idea or goal?
    ask_at: "21:30"
```

Dos tipos: **`ask`** (lo respondes) y **`auto`** (se calcula). Agregar un hábito es agregar un bloque, sin tocar código. `slept_by_22` se guarda en el día en que te levantas: "¿dormiste antes de las 22 anoche?".

El **bloque personal** es para explorar las ideas que registras durante el día y decidir si valen la pena. Por eso el cierre del día y la revisión semanal te muestran las ideas que siguen sin explorar.

### Diseño que obliga a cumplir

- **No existe "no sé":** un hábito sin responder cuenta como fallo en el heatmap.
- **Para cerrar el día hay que responder todo:** el cierre pregunta lo pendiente con botones Yes/No, más el ánimo si no lo registraste.
- **Preguntas a su hora:** al llegar el `ask_at` de un hábito sin responder, el bot pregunta.
- **Un día cerrado ya no se edita desde el bot.** El heatmap dice la verdad.
- **Revisión del domingo:** rachas, el hábito más débil, el % de la semana y las ideas sin explorar.

## Flujos

### Mi día

| Hora | Yo | Sistema |
|---|---|---|
| 07:10 | Botón *Woke up* | `log wake`. Pregunta `slept_by_22`. Si ayer quedó abierto, ofrece cerrarlo primero |
| Desayuno, lonche, cena | Botón *Meal* (+ texto) | `log meal`. Al tercero, `meals_3` queda en sí |
| En camino | Nota de voz "idea: …" | Whisper → intérprete → `log idea` |
| 18:00 | "Can't go to gym, stayed with friends" | `check gym = no` + nota. (Fase 12) la agenda reacomoda el día y avisa |
| Cualquier momento | Botón *Mood* | `log mood` 1–5 + palabras. El bot lo pregunta a media tarde si no hay ninguno |
| 21:00–21:30 | (te pregunta) | Hábitos pendientes con Yes/No |
| Noche | *Close day* | Pendientes y ánimo → resumen → Claude escribe la daily en Obsidian → "Day closed · 6/7" |

### Un mensaje, de principio a fin

```mermaid
sequenceDiagram
    participant U as Yo (celular)
    participant TG as Canal Telegram
    participant K as Kernel
    participant I as Intérprete
    participant M as Módulo
    participant S as Registro del día
    U->>TG: texto, voz o botón
    TG->>TG: ¿chat_id permitido? si no, se ignora
    TG->>K: IncomingMessage (voz ya transcrita)
    K->>I: ¿qué intención es? (reglas → Ollama)
    I-->>K: Intent validado contra el esquema
    K->>M: handle(intent)
    M->>S: guarda Event
    M-->>K: Reply
    K-->>TG: "Saved: gym ✗ (stayed with friends)"
    K-)M: el evento se reparte a los módulos que escuchan
```

Si nadie entiende el mensaje, se guarda como `log note` del diario. Nunca se pierde nada.

### Cerrar el día

```mermaid
stateDiagram-v2
    [*] --> Abierto
    Abierto --> Cerrando: Close day
    Abierto --> Alerta: 23:00 sin cerrar
    Alerta --> Cerrando: Close now
    Alerta --> Abierto: Remind me in 1h
    Alerta --> Pospuesto: Tomorrow morning
    Pospuesto --> Cerrando: al despertar, Close now
    Cerrando --> Cerrando: preguntas pendientes
    Cerrando --> Cerrado: Claude escribe la daily
    Cerrado --> [*]
```

Al cerrar, cada módulo aporta su parte del resumen (`close_day`). El kernel arma un prompt en inglés y el puerto `Assistant` se lo pasa a Claude, que usa la skill `second-brain-vault` para escribir `Daily/AAAA-MM-DD.md`, incluido este frontmatter:

```yaml
habits_done: 6
habits_total: 7
meals_3: true
slept_by_22: true
gym: false
reading: true
french_writing: true
study_block: true
personal_block: true
mood: 3
wake: "07:10"
```

El prompt también se guarda en `.harness/outbox/` para revisarlo o reenviarlo si algo falla.

## Ayudantes y por qué

| Puerto | Adaptador hoy | Después | Por qué |
|---|---|---|---|
| `Assistant` | `claude_desktop_gui`: pyautogui abre Claude Desktop, pega el prompt y da Enter | El mismo adaptador lee la respuesta: baja al final, pulsa *copiar* y lee el portapapeles (fase 12). Dexter como última opción | Reutiliza la skill y los conectores de Claude Desktop sin reinventar la escritura a Obsidian, y no depende de tener Claude Code en el plan ([ADR-0009](decisions/0009-claude-como-asistente-intercambiable.md)) |
| `Transcriber` | `whisper_cpp` con `small`, en inglés | `turbo` si la calidad no alcanza | Ya instalado en `video-edit-tool`. ~11 s por cada 30 s de audio en CPU |
| `Interpreter` | Reglas → Ollama (perfil `fast` = `llama3.1:8b`, salida con JSON schema) | — | La salida de cualquier modelo se valida contra el esquema antes de guardar |
| `Notifier` | Telegram | — | Para que los módulos y recordatorios te escriban |

**Modelo local para tareas con agente o intérprete:** `llama3.1:8b` (perfil `fast`). Es el más rápido en esta PC según mis pruebas. Lo pesado y con conectores va a Claude Desktop.

Se acepta que los datos de este flujo pasen por Claude. El proveedor se puede cambiar en la config cuando haya un modelo local con capacidad suficiente.

## Página

React + TypeScript + Tailwind + shadcn/ui, servida por FastAPI solo en `127.0.0.1` (en casa). El acceso desde fuera con Tailscale queda para la última fase.

Estilo sencillo, tomado de la página de referencia (Steelman Labs):

| Elemento | Valor |
|---|---|
| Fondo | `#0e0e0e`, con una cuadrícula de puntos muy tenue |
| Tipografía | Lora en todo, cargada localmente (`@fontsource/lora`) |
| Texto | `#d6d6d6`. Secundario `#a0a0a0`. Títulos `#f2f2f2`, peso 500, interletrado −0.025em |
| Columna | Lectura a 680 px como máximo. Encabezado a 1120 px |
| Navegación | Minúsculas, gris, sin adornos |
| Tarjetas | Borde fino (`1px`, ~`#262626`), sin sombras, esquinas pequeñas |

Páginas iniciales: **Today** (hábitos de hoy, comidas, ánimo, ideas y registro rápido), **Heatmap** (un año estilo GitHub; el tono es el % de hábitos cumplidos) y **Goals** (fase 11).

## Fases

Cada fase deja algo usable. Las fases 2 a 5 del plan anterior quedan en pausa ([roadmap](roadmap.md)).

| Fase | Entrega | Se usa así |
|---|---|---|
| 6. Núcleo modular | Kernel, eventos, días, módulo `tracker`, CLI | `uv run harness check gym yes` y `uv run harness today` |
| 7. Telegram | Canal con allowlist y botones, módulo `journal` | Registrar todo el día desde el celular |
| 8. Cierre del día | Cierre obligatorio, `Assistant` con Claude Desktop, recordatorios y alerta de cierre | En la noche el día queda en Obsidian |
| 9. Página | API FastAPI y front con Today y Heatmap | Abrirla en casa |
| 10. Voz e intérprete | Whisper y texto libre con Ollama validado | Notas de voz desde el gym |
| 11. Metas | Lectura de metas del vault y página Goals | Ver el % de cada meta |
| 12. Agenda | Respuesta de Claude por GUI, módulo `agenda`, Todoist y Calendar | "No gym" → agenda reacomodada en Telegram |
| 13. Acceso remoto | Tailscale | La página desde el celular, fuera de casa |

## Metas en Obsidian

Las notas de metas se crean y editan desde Claude Desktop con el MCP de Obsidian. Python solo las lee (fase 11). Formato:

```markdown
---
type: goal
status: active        # active | paused | done
area: <área>
target_date: AAAA-MM-DD
---
# <Meta>
## Why
## Milestones
- [ ] Hito concreto y verificable
## Log
- [[AAAA-MM-DD]]: avance
```

El % de una meta es: casillas marcadas bajo `## Milestones` ÷ total. El prompt para preparar las metas está en la [bitácora de esta sesión](sessions/2026-12-12-centro-de-mando.md#prompt-para-preparar-las-metas).

## Riesgos aceptados

- **La PC de casa debe estar encendida, desbloqueada y con Claude Desktop disponible** para el adaptador GUI. Me encargo de dejarla así. Si el cierre falla, el prompt queda en `.harness/outbox/` y el día sigue abierto.
- **Leer la respuesta por GUI es frágil.** Depende del diseño de Claude Desktop (botón de copiar, tiempos). Se calibra en la config, tiene tiempo máximo y, si falla, el bot avisa. Las llamadas van en fila porque la pantalla es una sola. Si resulta demasiado frágil, la última opción es un adaptador con Dexter.
- **El skill nocturno escribe la daily completa.** El prompt de cierre le pide conservar lo que ya exista en la nota y escribir el frontmatter.
- **Whisper se equivoca con ruido.** El bot responde "Heard: …" para que lo veas y corrijas.
- **Sin sincronización robusta:** todo vive en la PC de casa. Telegram guarda los mensajes unas 24 h si la PC estaba apagada, y se procesan con la fecha en que los mandé.

## Alternativas descartadas

- **Que Python escriba directo en Obsidian:** obligaba a reinventar la edición segura de notas, y Claude ya lo hace con contexto ([ADR-0008](decisions/0008-eventos-en-jsonl-y-claude-escribe-el-vault.md)).
- **Base de datos (SQLite):** un archivo JSONL por día alcanza. Son pocos datos y se leen en milisegundos.
- **Telaraña (módulos conectados entre sí):** cada conexión directa ata dos módulos. Con el bus de eventos, quitar uno no rompe a los demás.
- **Agent loop con tools para registrar hábitos:** es un flujo fijo; un agente solo agrega formas de fallar.
- **Webhooks de Telegram:** necesitan una URL pública. Se usa polling.
- **faster-whisper:** dependencias pesadas, cuando whisper.cpp ya está instalado y medido.
- **`claude -p` para obtener respuestas:** depende de tener Claude Code en el plan; si bajo de plan, se rompe. La GUI usa lo que ya funciona en Claude Desktop.
- **CLI de chat (T1.3) antes de esto:** el chat con Ollama ya lo tengo resuelto por fuera.
