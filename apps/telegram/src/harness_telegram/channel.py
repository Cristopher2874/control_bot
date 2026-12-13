"""Lógica del canal, sin tipos de Telegram: así se prueba sin conectarse.

Traduce texto, botones del teclado y botones inline a ``Intent`` y los despacha al kernel.
"""

import time
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path

from harness.kernel import (
    Command,
    DayClosedError,
    Intent,
    Kernel,
    ModuleNotActiveError,
    Reply,
)
from harness.kernel.events import Value
from harness.ports.transcriber import Transcriber, TranscriptionError

KEYBOARD_COLUMNS = 2
SKIP = "/skip"


def build_keyboard(commands: Sequence[Command]) -> list[list[str]]:
    """Teclado persistente con los botones de los módulos activos, en filas de 2."""
    labels = [c.label for c in commands]
    return [labels[i : i + KEYBOARD_COLUMNS] for i in range(0, len(labels), KEYBOARD_COLUMNS)]


def _parse_value(raw: str) -> Value:
    if raw == "":
        return None
    if raw in ("yes", "no"):
        return raw == "yes"
    if raw.lstrip("-").isdigit():
        return int(raw)
    return raw


def parse_callback(data: str) -> Intent:
    """``module:action:key:value`` → ``Intent``. ``yes``/``no`` → bool; dígitos → int."""
    parts = data.split(":", 3) + ["", "", ""]
    module, action, key, value = parts[:4]
    if not module or not action:
        raise ValueError(f"callback_data inválido: {data!r}")
    return Intent(module, action, key=key or None, value=_parse_value(value), source="telegram")


@dataclass
class ChatState:
    awaiting: Intent | None = None
    closing: date | None = None  # día que se está cerrando, pregunta por pregunta


class Channel:
    """Un solo chat permitido. Todo update de otro chat se ignora sin responder."""

    def __init__(
        self, kernel: Kernel, allowed_chat_id: int, transcriber: Transcriber | None = None
    ) -> None:
        self.kernel = kernel
        self.allowed_chat_id = allowed_chat_id
        self.transcriber = transcriber
        self._states: dict[int, ChatState] = {}

    def is_allowed(self, chat_id: int | None) -> bool:
        return chat_id is not None and chat_id == self.allowed_chat_id

    def _gate(self, chat_id: int | None, kind: str) -> bool:
        allowed = self.is_allowed(chat_id)
        self.kernel.trace("message_received", kind=kind, authorized=allowed)
        return allowed

    def keyboard(self) -> list[list[str]]:
        return build_keyboard(self.kernel.commands())

    def handle_text(
        self, chat_id: int | None, text: str, ts: datetime | None = None
    ) -> Reply | None:
        text = text.strip()
        command = next((c for c in self.kernel.commands() if c.label == text), None)
        if not self._gate(chat_id, "button" if command else "text"):
            return None
        assert chat_id is not None
        state = self._states.setdefault(chat_id, ChatState())

        if text == SKIP:
            state.awaiting = None
            return self._advance(state, Reply("Skipped.")) if state.closing else Reply("Skipped.")
        if command is not None:
            state.awaiting = None  # tocar otro botón cancela lo que se esperaba
            state.closing = None  # y también un cierre a medias
            intent = Intent(command.module, command.name, source="telegram", ts=ts)
        elif state.awaiting is not None:
            intent = replace(state.awaiting, note=text, source="telegram", ts=ts)
            state.awaiting = None
        else:
            understood = self.kernel.interpret(text)
            fell_back = understood is None and "journal" in self.kernel.modules
            if understood is not None:
                who = understood.module
            else:
                who = "fallback_note" if fell_back else None
            self.kernel.trace("interpret_result", module=who)  # nunca el texto
            if understood is not None:
                intent = replace(understood, source="telegram", ts=ts)
            elif fell_back:
                # Nada se pierde: lo que nadie entendió queda como nota del diario (T7.2).
                intent = Intent("journal", "log", key="note", note=text, source="telegram", ts=ts)
            else:
                return Reply("Not understood. Use the buttons, or e.g. 'gym yes'.")
        return self._dispatch(state, intent)

    def transcribe(self, chat_id: int | None, audio: Path, duration_s: float) -> str:
        """Nota de voz → texto. Después, el texto sigue por ``handle_text`` como uno escrito.

        No toca el kernel (salvo la traza), así que puede correr sin bloquear al bot.
        Lanza ``TranscriptionError`` con un mensaje corto si algo falla.
        """
        if not self._gate(chat_id, "voice"):
            raise PermissionError("chat not allowed")
        config = self.kernel.config.transcriber
        if self.transcriber is None or config is None:
            raise TranscriptionError("Voice notes are not set up (transcriber in app.yaml).")
        started = time.perf_counter()
        ok = False
        try:
            text = self.transcriber.transcribe(audio, config.language)
            ok = True
            return text
        finally:
            # Metadatos solamente: nunca el texto transcrito.
            self.kernel.trace(
                "transcribed",
                model=self.transcriber.name,
                audio_s=round(duration_s, 1),
                ms=round((time.perf_counter() - started) * 1000),
                ok=ok,
            )

    def handle_callback(
        self, chat_id: int | None, data: str, ts: datetime | None = None
    ) -> Reply | None:
        if not self._gate(chat_id, "callback"):
            return None
        assert chat_id is not None
        state = self._states.setdefault(chat_id, ChatState())
        try:
            intent = replace(parse_callback(data), ts=ts)
        except ValueError:
            return Reply("That button is no longer valid.")
        return self._dispatch(state, intent)

    def _dispatch(self, state: ChatState, intent: Intent) -> Reply | None:
        if (intent.module, intent.action) == ("day", "close") and self.kernel.closer is not None:
            # 🌙 Close day del teclado o "Close now" de una alerta: cierre pregunta por pregunta.
            state.awaiting = None
            state.closing = self.kernel.closer.target_day()
            return self._advance(state)
        if state.closing is not None:
            # Mientras se cierra un día, las respuestas van a ese día (puede ser ayer).
            intent = replace(intent, day=state.closing)
        try:
            reply = self.kernel.dispatch(intent)
        except DayClosedError:
            return Reply("That day is already closed.")
        except ModuleNotActiveError:
            return Reply("That module is not active.")
        except Exception as error:  # el bot no debe caerse por un error de un módulo
            self.kernel.trace("dispatch_failed", module=intent.module, error=type(error).__name__)
            return Reply(f"Something went wrong ({type(error).__name__}).")
        if reply is None:
            # Un módulo que no atiende la acción no debe dejar al usuario sin respuesta.
            self.kernel.trace("unhandled_intent", module=intent.module, action=intent.action)
            return Reply("Nothing to do for that.")
        if reply.awaiting is not None:
            state.awaiting = reply.awaiting
        elif state.closing is not None:
            return self._advance(state, reply)
        return reply

    def _advance(self, state: ChatState, before: Reply | None = None) -> Reply:
        """Siguiente paso del cierre: otra pregunta o, si no queda ninguna, cerrar."""
        assert self.kernel.closer is not None
        try:
            step = self.kernel.closer.step(state.closing)
        except Exception as error:
            state.closing = None
            self.kernel.trace("close_failed", error=type(error).__name__)
            return Reply(f"Could not close the day ({type(error).__name__}).")
        if step.closed:
            state.closing = None
        if before is None:
            return step.reply
        return Reply(f"{before.text}\n\n{step.reply.text}", buttons=step.reply.buttons)
