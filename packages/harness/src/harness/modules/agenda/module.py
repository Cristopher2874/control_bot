"""Módulo agenda (T12.1).

Cuando respondes "no" a un hábito con ``reschedule: true``, le pide a Claude (por el puerto
``Assistant``) que reacomode el resto de hoy y te manda por Telegram lo que cambió. Todo
eso corre en un hilo aparte: la respuesta del bot nunca espera a Claude.

La respuesta de Claude solo se reenvía como texto. Nunca se interpreta como acción en la PC.
"""

import threading
from collections.abc import Callable
from datetime import date
from pathlib import Path
from string import Template
from typing import Any

from harness.kernel.assist import ask_assistant
from harness.kernel.events import Event
from harness.kernel.module import Command, Ctx, Intent, Module, Reply
from harness.modules.tracker.habits import Habit, load_habits

AGENDA_PROMPT = (
    "Use the agenda-and-tasks skill to list what is left for me today "
    "(calendar events and Todoist tasks), in time order. "
    "Do not ask me anything. Reply with a short list only, one item per line."
)


def _in_thread(job: Callable[[], None]) -> None:
    threading.Thread(target=job, daemon=True, name="agenda").start()


class AgendaModule(Module):
    name = "agenda"
    label = "Agenda"

    def __init__(self, ctx: Ctx, config: dict[str, Any]) -> None:
        super().__init__(ctx, config)
        self.max_per_day = int(config.get("max_replans_per_day", 3))
        self.prompt_file = Path(config.get("replan_prompt", "config/prompts/replan.md"))
        # Los hábitos son del tracker: se leen de su mismo archivo, sin depender del módulo.
        tracker = ctx.config.module_config.get("tracker", {})
        habits = load_habits(Path(tracker.get("habits_file", "config/habits.yaml")))
        self.reschedule: dict[str, Habit] = {h.key: h for h in habits if h.reschedule}
        self.background: Callable[[Callable[[], None]], None] = _in_thread  # tests: en línea
        self._replans: dict[date, int] = {}  # en memoria: reiniciar el bot reinicia la cuenta
        self._count_lock = threading.Lock()

    # --- contrato de módulo ---------------------------------------------------------

    def commands(self) -> list[Command]:
        return [Command("show", "📅 Agenda", self.name)]

    def handle(self, intent: Intent) -> Reply | None:
        if intent.action != "show":
            return None
        if self.ctx.assistant is None or self.ctx.notifier is None:
            return Reply("The agenda needs Claude and Telegram.")
        self.background(lambda: self._ask("agenda", AGENDA_PROMPT, "📅 Today:\n"))
        return Reply("Asking Claude for the rest of today…")

    def on_event(self, event: Event) -> None:
        if (event.module, event.kind, event.value) != ("tracker", "check", False):
            return
        habit = self.reschedule.get(event.key)
        if habit is None or event.day != self.ctx.days.today():
            return  # al cerrar un día anterior no hay nada que reacomodar
        if self.ctx.assistant is None or self.ctx.notifier is None:
            self.ctx.trace("replan_skipped", habit=habit.key, reason="no assistant or notifier")
            return
        with self._count_lock:
            done = self._replans.get(event.day, 0)
            if done >= self.max_per_day:
                self.ctx.trace("replan_skipped", habit=habit.key, reason="daily limit")
                return
            self._replans[event.day] = done + 1
        prompt = self._replan_prompt(habit, event)
        self.background(lambda: self._ask(habit.key, prompt, "Agenda adjusted:\n"))

    # --- pedidos a Claude ---------------------------------------------------------------

    def _replan_prompt(self, habit: Habit, event: Event) -> str:
        local = event.ts.astimezone(self.ctx.config.tz)
        return Template(self.prompt_file.read_text(encoding="utf-8")).safe_substitute(
            day=event.day.isoformat(),
            time=local.strftime("%H:%M"),
            habit=habit.label,
            note=event.note or "(no note)",
        )

    def _ask(self, what: str, prompt: str, header: str) -> None:
        result = ask_assistant(self.ctx.assistant, prompt, self.ctx.trace)
        event_name = "agenda_requested" if what == "agenda" else "replan_requested"
        self.ctx.trace(event_name, habit=None if what == "agenda" else what, ok=result.ok)
        if result.ok and result.text:
            self.ctx.notifier.send(header + result.text)
        else:
            self.ctx.notifier.send(f"Couldn't reach Claude for the agenda ({result.error}).")
