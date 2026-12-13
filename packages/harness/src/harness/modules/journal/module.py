"""Módulo journal: despertar, comidas, ideas, ánimo y notas del día.

Los eventos son de solo agregar. Una nota que llega *después* de una comida o de un ánimo
se guarda como ``log note`` con ``value`` = id del evento al que pertenece.
"""

import re
from datetime import date, time
from typing import Any

from harness.kernel.events import Event
from harness.kernel.module import (
    Button,
    CloseContribution,
    Command,
    Intent,
    IntentSpec,
    Module,
    Reply,
)
from harness.kernel.scheduler import Job

KEYS = ("wake", "meal", "idea", "mood", "note")
MEAL_WORDS = ("breakfast", "lunch", "dinner")
MOOD_QUESTION = "How was your mood today? (1 = bad, 5 = great)"


def mood_buttons() -> list[list[Button]]:
    return [[Button(str(n), f"journal:log:mood:{n}") for n in range(1, 6)]]


class JournalModule(Module):
    name = "journal"
    label = "Journal"

    _RULES: list[tuple[str, re.Pattern[str]]] = [
        ("wake", re.compile(r"^(?:woke up|wake)\b[\s,.:;-]*(.*)$", re.I)),
        ("meal", re.compile(r"^(meal|ate|breakfast|lunch|dinner)\b[\s,.:;-]*(.*)$", re.I)),
        ("idea", re.compile(r"^idea[:\s][\s:]*(.+)$", re.I)),
        ("mood", re.compile(r"^mood\s*([1-5])\b[\s,.:;-]*(.*)$", re.I)),
        ("note", re.compile(r"^note[:\s][\s:]*(.+)$", re.I)),
    ]

    # --- contrato de módulo ---------------------------------------------------------

    def commands(self) -> list[Command]:
        return [
            Command("wake", "🌅 Woke up", self.name),
            Command("meal", "🍽 Meal", self.name),
            Command("idea", "💡 Idea", self.name),
            Command("mood", "🙂 Mood", self.name),
        ]

    def parse(self, text: str) -> Intent | None:
        text = text.strip()
        for key, rule in self._RULES:
            match = rule.match(text)
            if not match:
                continue
            groups = match.groups()
            if key == "meal":
                word, rest = groups[0].lower(), groups[1].strip()
                if word in MEAL_WORDS:  # "lunch tacos" → nota "lunch: tacos"
                    rest = f"{word}: {rest}" if rest else word
                return Intent(self.name, "log", key="meal", note=rest or None)
            if key == "mood":
                note = groups[1].strip() or None
                return Intent(self.name, "log", key="mood", value=int(groups[0]), note=note)
            note = groups[-1].strip() or None
            return Intent(self.name, "log", key=key, note=note)
        return None

    def intents(self) -> list[IntentSpec]:
        return [
            IntentSpec(self.name, "log", ("wake",), "none", "The user just woke up."),
            IntentSpec(
                self.name, "log", ("meal",), "none",
                "The user ate something; note says which meal and what.",
            ),
            IntentSpec(
                self.name, "log", ("idea",), "none",
                "Only when the user proposes an idea, plan or project to try "
                "('idea:', 'what if', 'I could build...'); note is the idea. "
                "A remark about something that happened is not an idea.",
                needs_note=True,
            ),
            IntentSpec(
                self.name, "log", ("mood",), "int1_5",
                "Only when the user rates their mood with a number.",
            ),
        ]

    def handle(self, intent: Intent) -> Reply | None:
        match intent.action:
            case "wake" | "meal":  # botones del teclado
                log = Intent(self.name, "log", key=intent.action, source=intent.source,
                             ts=intent.ts, day=intent.day)
                return self._log(log)
            case "idea":
                return Reply("What's the idea?", awaiting=Intent(self.name, "log", key="idea"))
            case "mood":
                return Reply(MOOD_QUESTION, buttons=mood_buttons())
            case "log":
                return self._log(intent)
            case "annotate":
                return self._annotate(intent)
        return None

    # --- acciones -------------------------------------------------------------------

    def log(self, intent: Intent) -> Event:
        """Valida y guarda un registro. ``ValueError`` si no es válido (Telegram y web)."""
        key = intent.key
        if key not in KEYS:
            raise ValueError(f"Unknown journal entry: {key}. Use one of: {', '.join(KEYS)}.")
        ts = (intent.ts or self.ctx.now()).astimezone(self.ctx.config.tz)
        value: Any = None
        if key == "wake":
            value = ts.strftime("%H:%M")
        elif key == "mood":
            mood = intent.value
            if isinstance(mood, bool) or not isinstance(mood, int) or not 1 <= mood <= 5:
                raise ValueError("Mood must be a number from 1 to 5.")
            value = mood
        elif key in ("idea", "note") and not intent.note:
            raise ValueError(f"Empty {key}: nothing saved.")

        event = self.ctx.event(self.name, "log", key, value=value, note=intent.note,
                               source=intent.source, ts=intent.ts, day=intent.day)
        return self.ctx.record(event)

    def _log(self, intent: Intent) -> Reply:
        try:
            event = self.log(intent)
        except ValueError as error:
            buttons = mood_buttons() if intent.key == "mood" else []
            return Reply(str(error), buttons=buttons)
        return self._confirm(event)

    def router(self) -> Any:
        from harness.modules.journal.api import build_router  # FastAPI solo si hay web

        return build_router(self)

    def events(self, day: date) -> list[Event]:
        return sorted(self._events(day), key=lambda e: e.ts)

    def _confirm(self, event: Event) -> Reply:
        later_note = Intent(self.name, "annotate", value=event.id)
        ask = "Add a note, or /skip." if event.note is None else None
        saved = f" Note: {event.note}" if event.note else ""  # para corregir si se entendió mal
        match event.key:
            case "wake":
                return Reply(f"Good morning. Woke up at {event.value}.")
            case "meal":
                n = sum(1 for e in self._events(event.day) if e.key == "meal")
                text = f"Meal {n} logged.{saved}" + (f" {ask}" if ask else "")
                return Reply(text, awaiting=later_note if ask else None)
            case "mood":
                text = f"Mood {event.value} saved.{saved}" + (f" {ask}" if ask else "")
                return Reply(text, awaiting=later_note if ask else None)
            case "idea":
                return Reply(f"Idea saved.{saved}")
        return Reply("Note saved.")

    def _annotate(self, intent: Intent) -> Reply:
        if not intent.note or not isinstance(intent.value, str):
            return Reply("Nothing to add.")
        event = self.ctx.event(self.name, "log", "note", value=intent.value, note=intent.note,
                               source=intent.source, ts=intent.ts, day=intent.day)
        self.ctx.record(event)
        return Reply("Note added.")

    # --- recordatorio y semana (T8.2) ------------------------------------------------

    def jobs(self) -> list[Job]:
        at = time.fromisoformat(str(self.config.get("mood_ask_at", "15:00")))
        return [Job("journal.mood", at, self._ask_mood)]

    def _ask_mood(self) -> None:
        notifier = self.ctx.notifier
        today = self.ctx.days.today()
        if notifier is None or any(e.key == "mood" for e in self._events(today)):
            return
        notifier.send(MOOD_QUESTION, mood_buttons())

    def weekly_review(self, start: date, end: date) -> str:
        events = [
            e for day_events in self.ctx.store.read_range(start, end).values()
            for e in day_events
            if e.module == self.name and e.key in ("idea", "mood")
        ]
        moods = [e.value for e in events if e.key == "mood" and isinstance(e.value, int)]
        ideas = [e for e in events if e.key == "idea" and e.note]
        lines = []
        if moods:
            lines.append(f"Mood: {sum(moods) / len(moods):.1f}/5 average")
        lines.append(f"Ideas this week: {len(ideas)}")
        lines += [f"- {e.day:%a}: {e.note}" for e in ideas]
        return "\n".join(lines)

    # --- cierre ---------------------------------------------------------------------

    def _events(self, day: date) -> list[Event]:
        return [e for e in self.ctx.store.read_day(day) if e.module == self.name]

    def close_day(self, day: date) -> CloseContribution:
        events = sorted(self._events(day), key=lambda e: e.ts)
        moods = [e for e in events if e.key == "mood"]
        wakes = [e for e in events if e.key == "wake"]
        meals = [e for e in events if e.key == "meal"]

        questions = [] if moods else [Reply(MOOD_QUESTION, buttons=mood_buttons())]
        frontmatter: dict[str, Any] = {
            "mood": moods[-1].value if moods else None,
            "wake": wakes[0].value if wakes else None,
            "meals": len(meals),
        }
        return CloseContribution(
            questions=questions, digest=self._digest(events), frontmatter=frontmatter
        )

    def _digest(self, events: list[Event]) -> str:
        ids = {e.id for e in events}
        attached: dict[str, list[str]] = {}
        for e in events:
            if e.key == "note" and isinstance(e.value, str) and e.value in ids and e.note:
                attached.setdefault(e.value, []).append(e.note)

        lines = ["Journal:"]
        for e in events:
            if e.key == "note" and isinstance(e.value, str) and e.value in ids:
                continue  # ya va pegada a su comida o ánimo
            notes = [n for n in [e.note, *attached.get(e.id, [])] if n]
            extra = f" ({'; '.join(notes)})" if notes else ""
            local = e.ts.astimezone(self.ctx.config.tz)  # Telegram manda la hora en UTC
            lines.append(f"- {local:%H:%M} {_title(e)}{extra}")
        return "\n".join(lines) if len(lines) > 1 else "Journal: nothing logged."


def _title(e: Event) -> str:
    match e.key:
        case "wake":
            return "Woke up"
        case "meal":
            return "Meal"
        case "mood":
            return f"Mood {e.value}/5"
        case "idea":
            return "Idea"
    return "Note"
