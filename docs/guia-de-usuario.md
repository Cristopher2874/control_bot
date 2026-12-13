# Guía de usuario: el centro de mando

Cómo arrancarlo y cómo usarlo durante el día. Todo lo que escribes o dices va en **inglés**.

## 1. Antes de arrancar

La PC de casa tiene que estar encendida, **sin suspenderse** y con la sesión de Windows abierta. Lo demás:

| Qué | Para qué | Si falta |
|---|---|---|
| **Claude Desktop**, con tu sesión | Escribe la daily al cerrar el día y reacomoda la agenda | El cierre se queda en `.harness/outbox/` |
| **Ollama** con `llama3.1:8b` | Entender frases libres ("skipped gym, too tired") | Funcionan los botones y las frases fijas; lo demás se guarda como nota |
| **whisper.cpp y ffmpeg** (ya configurados en `.env`) | Notas de voz | La voz se rechaza con un aviso |
| **`.env`** con el token y el `chat_id` de Telegram | El bot | El bot no arranca |

Mientras Claude trabaja (al cerrar el día o al reacomodar la agenda), **el harness usa el mouse y el teclado**: no toques la PC por uno o dos minutos. Para abortar, lleva el mouse a una esquina de la pantalla.

## 2. Arrancarlo

Dos terminales en la carpeta del proyecto, cada una con un proceso que se queda corriendo.

El bot de Telegram (recordatorios incluidos):

```powershell
uv run harness-telegram
```

La página local:

```powershell
uv run harness-web
```

Abre `http://127.0.0.1:8765`. Solo funciona en esta PC.

La primera vez, manda `/start` al bot para que aparezca el teclado con los botones. El bot solo responde a tu chat; cualquier otro se ignora.

Para detenerlos, `Ctrl+C` en cada terminal. Lo registrado no se pierde: vive en `.harness/days/`.

## 3. Un día normal

El día empieza a las **04:00**. Lo que registres a la 1 a. m. cuenta para el día anterior.

```mermaid
flowchart LR
    A["🌅 Woke up"] --> B["Comidas, ideas, ánimo,<br/>avances de metas"]
    B --> C["21:00–21:30<br/>el bot pregunta tus hábitos"]
    C --> D["🌙 Close day"]
    D --> E["Claude escribe<br/>la daily en Obsidian"]
```

### En la mañana

- Toca **🌅 Woke up**: guarda la hora y te pregunta si dormiste antes de las 22:00.
- Si a las **09:00** no has registrado que despertaste, el bot te ofrece cerrar los días que quedaron abiertos.

### Durante el día

| Quieres registrar | Botón | O escribe |
|---|---|---|
| Una comida | 🍽 Meal (después te pide una nota opcional) | `lunch tacos`, `ate chicken and rice` |
| Una idea | 💡 Idea | `idea: a habit app for my mom` |
| Tu ánimo (1–5) | 🙂 Mood | `mood 4 tired but ok` |
| Un hábito | ✅ Habits, y luego ✓ o ✗ | `gym no stayed with friends`, `reading yes` |
| Avance de una meta | — | `progress the next launch: sent the beta invites` |
| Cualquier otra cosa | — | Texto libre: si nadie lo entiende, queda como nota del día |

- **Frases naturales:** "had a late lunch, tacos" o "skipped the gym, too tired" también funcionan; las interpreta Ollama. El bot siempre responde qué guardó (por ejemplo "Saved: Gym ✗ (too tired)"). Si lo entendió mal, vuelve a registrarlo bien: gana la última respuesta.
- **Notas de voz:** mándalas en inglés. El bot responde "Heard: …" con lo que entendió y lo registra como si lo hubieras escrito. Tarda unos segundos.
- **Si no registraste tu ánimo, a las 15:00 te lo pregunta.**
- **🎯 Goals:** tus metas activas del vault con su avance, por ejemplo "B-Model · 3/7 · 43%".
- **📅 Agenda:** le pide a Claude lo que te queda hoy y te lo manda cuando lo tiene.

### Si te saltas un hábito importante

Si respondes **no** a gym, study block o personal block, el bot guarda la respuesta al instante. Después, en segundo plano, le pide a Claude que reacomode el resto del día en Calendar y Todoist. En uno o dos minutos te llega "Agenda adjusted: …" con los cambios; revísalos en tus apps. Lo hace como máximo 3 veces al día, y solo si respondes desde Telegram.

### En la noche

- **21:00** te pregunta por el gym, y a las **21:30** por reading, French writing, study block y personal block. Responde con los botones.
- Toca **🌙 Close day** cuando termines el día:
  1. Te hace una por una las preguntas que falten (hábitos sin responder, ánimo). Responde con los botones o salta con `/skip`.
  2. Manda el resumen a Claude Desktop, que escribe `Daily/<día>.md` y pasa los avances a tus metas.
  3. Responde "Day closed · written by Claude". Si Claude no confirmó a tiempo: "sent (no confirmation)". En los dos casos el día queda cerrado.
- Mientras cierras, el bot espera a Claude (hasta 5 minutos) y no responde otros mensajes.
- Si a las **23:00** no has cerrado, te alerta con tres opciones: **Close now**, **Remind me in 1h** o **Tomorrow morning**.
- Un día cerrado ya no acepta registros.

### Los domingos

A las **20:00** llega la revisión semanal: porcentaje y racha de cada hábito, el más flojo, tu ánimo promedio y las ideas de la semana.

## 4. La página

En `http://127.0.0.1:8765`:

- **today:** los hábitos del día con botones Yes/No, el diario (despertar, comidas, ideas, ánimo) y tus 3 metas más cercanas.
- **habits:** el heatmap del último año y la racha de cada hábito.
- **goals:** cada meta con su barra de avance y su fecha objetivo.

La página y el bot escriben en el mismo registro: lo que marques en uno aparece en el otro.

## 5. Desde la terminal (opcional)

```powershell
uv run harness today
```

Otros comandos:

- `uv run harness check gym no --note "stayed with friends"`
- `uv run harness log meal oatmeal with banana`
- `uv run harness close --dry-run`: arma el prompt del cierre sin mandarlo ni cerrar el día.
- `uv run harness assistant-test`: comprueba que el copiado de Claude Desktop sigue calibrado.

## 6. Si algo falla

| Síntoma | Qué revisar |
|---|---|
| El bot no responde | Que siga corriendo la terminal de `harness-telegram`. |
| No llegan recordatorios | Lo mismo: los recordatorios viven en el bot. Llegan con hasta 5 minutos de retraso. |
| "sent (no confirmation)" al cerrar | Mira Claude Desktop. El prompt también está en `.harness/outbox/<día>-close.md`, por si quieres pegarlo a mano. |
| Claude no copia bien la respuesta | Corre `uv run harness assistant-test`. Si falla, recalibra con `uv run python lab/experiments/gui_copy_calibrate.py`. |
| Las frases libres terminan como notas | Revisa que Ollama esté abierto. |
| "Couldn't transcribe" | Revisa `HARNESS_WHISPER_DIR` en `.env` y que `ffmpeg` siga en el PATH. |
| 🎯 Goals dice "No vault configured" | Revisa `HARNESS_VAULT_DIR` en `.env`. |

Las trazas de cada día están en `.harness/traces/`. Guardan solo metadatos (qué pasó, cuánto tardó, si salió bien), nunca lo que escribiste.

## 7. El primer día

- **Es domingo:** a las 20:00 llega la revisión semanal. Esta primera tendrá pocos datos.
- **El 12 de diciembre ya está cerrado.** El día 13 empieza limpio a las 04:00.
- Usa los botones y escribe libre sin miedo: nada se pierde, y lo que el bot no entienda queda como nota.
- Al final del día, anota qué te estorbó (un recordatorio a mala hora, una frase que no entendió, un botón que faltó). Con eso se ajustan `config/habits.yaml`, `config/app.yaml` o la siguiente tarea.
