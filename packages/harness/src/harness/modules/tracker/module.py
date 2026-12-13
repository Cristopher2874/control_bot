"""Módulo tracker: hábitos de sí o no, su estado del día y su aporte al cierre."""

import re
from dataclasses import dataclass
from functools import partial
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Literal

from harness.kernel.module import (
    Button,
    CloseContribution,
    Command,
    Ctx,
    Intent,
    IntentSpec,
    Module,
    Reply,
)
from harness.kernel.events import Event
from harness.kernel.scheduler import Job
from harness.modules.tracker.habits import Habit, load_habits

State = Literal["yes", "no", "pending"]
YES_WORDS = {"yes", "y", "done"}
NO_WORDS = {"no", "n", "skipped", "skip"}
ICONS: dict[State, str] = {"yes": "✅", "no": "❌", "pending": "⬜"}


@dataclass(frozen=True)
class HabitStatus:
    habit: Habit
    state: State
    note: str | None = None


class TrackerModule(Module):
    name = "tracker"
    label = "Habits"

    def __init__(self, ctx: Ctx, config: dict[str, Any]) -> None:
        super().__init__(ctx, config)
        self.habits = load_habits(Path(config.get("habits_file", "config/habits.yaml")))
        self._by_key = {h.key: h for h in self.habits}
        self._parse_re = self._build_parse_re()

    # --- estado del día -------------------------------------------------------------

    def status(self, day: date) -> list[HabitStatus]:
        events = self.ctx.store.read_day(day)
        result: list[HabitStatus] = []
        for habit in self.habits:
            if habit.auto is not None:
                # Cuenta registros de cualquier módulo: el tracker no depende del diario.
                count = sum(1 for e in events if e.kind == "log" and e.key == habit.auto.count_log)
                state: State = "yes" if count >= habit.auto.at_least else "pending"
                result.append(HabitStatus(habit, state, f"{count}/{habit.auto.at_least}"))
                continue
            answers = [
                e for e in events
                if e.module == self.name and e.kind == "check" and e.key == habit.key
            ]
            if not answers:
                result.append(HabitStatus(habit, "pending"))
            else:
                last = answers[-1]  # si respondiste dos veces, gana la última
                result.append(HabitStatus(habit, "yes" if last.value is True else "no", last.note))
        return result

    def score(self, day: date) -> tuple[int, int]:
        statuses = self.status(day)
        return sum(1 for s in statuses if s.state == "yes"), len(statuses)

    def pending(self, day: date) -> list[Habit]:
        return [s.habit for s in self.status(day) if s.state == "pending" and not s.habit.is_auto]

    # --- contrato de módulo ---------------------------------------------------------

    def commands(self) -> list[Command]:
        return [Command("show", "✅ Habits", self.name)]

    def _build_parse_re(self) -> re.Pattern[str]:
        aliases: dict[str, str] = {}
        for habit in self.habits:
            if habit.is_auto:
                continue
            for alias in (habit.key, habit.key.replace("_", " "), habit.label.lower()):
                aliases[alias] = habit.key
        self._aliases = aliases
        names = "|".join(re.escape(a) for a in sorted(aliases, key=len, reverse=True))
        answers = "|".join(sorted(YES_WORDS | NO_WORDS, key=len, reverse=True))
        return re.compile(rf"^({names})\s+({answers})\b[\s,.:;-]*(.*)$", re.IGNORECASE)

    def parse(self, text: str) -> Intent | None:
        match = self._parse_re.match(text.strip())
        if not match:
            return None
        alias, answer, note = match.groups()
        return Intent(
            self.name,
            "check",
            key=self._aliases[alias.lower()],
            value=answer.lower() in YES_WORDS,
            note=note.strip() or None,
        )

    def intents(self) -> list[IntentSpec]:
        asked = [h for h in self.habits if not h.is_auto]
        if not asked:
            return []
        habits = "; ".join(f"{h.key} = {h.question}" for h in asked)
        return [
            IntentSpec(
                self.name,
                "check",
                tuple(h.key for h in asked),
                "bool",
                "The user says whether they did a habit (true) or not (false); "
                f"a reason goes in note. Habits: {habits}",
            )
        ]

    def handle(self, intent: Intent) -> Reply | None:
        if intent.action == "show":
            return self._show()
        if intent.action == "check":
            return self._check(intent)
        return None

    def router(self) -> Any:
        from harness.modules.tracker.api import build_router  # FastAPI solo si hay web

        return build_router(self)

    def _show(self) -> Reply:
        day = self.ctx.days.today()
        statuses = self.status(day)
        done, total = self.score(day)
        lines = [f"Habits · {day:%a %d %b} · {done}/{total}"]
        for s in statuses:
            note = f" — {s.note}" if s.note else ""
            lines.append(f"{ICONS[s.state]} {s.habit.label}{note}")
        buttons = [_yes_no_buttons(h) for h in self.pending(day)]
        return Reply("\n".join(lines), buttons=buttons)

    def check(self, intent: Intent) -> Event:
        """Valida y guarda una respuesta. ``ValueError`` si no es válida (Telegram y web)."""
        habit = self._by_key.get(intent.key or "")
        if habit is None:
            raise ValueError(f"Unknown habit: {intent.key}")
        if habit.is_auto:
            raise ValueError(f"{habit.label} is calculated automatically.")
        if not isinstance(intent.value, bool):
            raise ValueError(f"{habit.label}: answer yes or no.")
        event = self.ctx.event(
            self.name, "check", habit.key, value=intent.value, note=intent.note,
            source=intent.source, ts=intent.ts, day=intent.day,
        )
        return self.ctx.record(event)

    def _check(self, intent: Intent) -> Reply:
        try:
            event = self.check(intent)
        except ValueError as error:
            return Reply(str(error))
        habit = self._by_key[event.key]
        done, total = self.score(event.day)
        mark = "✓" if intent.value else "✗"
        note = f" ({intent.note})" if intent.note else ""
        return Reply(f"Saved: {habit.label} {mark}{note} · {done}/{total}")

    # --- recordatorios (T8.2) ---------------------------------------------------------

    def _ask(self, habit: Habit) -> None:
        """Pregunta el hábito por Telegram, solo si hoy sigue pendiente."""
        notifier = self.ctx.notifier
        if notifier is None or habit not in self.pending(self.ctx.days.today()):
            return
        notifier.send(habit.question or habit.label, [_yes_no_buttons(habit)])

    def jobs(self) -> list[Job]:
        return [
            Job(f"tracker.ask.{h.key}", h.ask_at, partial(self._ask, h))
            for h in self.habits
            if h.ask_at is not None
        ]

    def on_event(self, event: Event) -> None:
        # Contrato por nombre con el diario: "log wake" dispara las preguntas on_wake.
        if event.kind != "log" or event.key != "wake":
            return
        for habit in self.habits:
            if habit.ask == "on_wake":
                self._ask(habit)

    # --- revisión semanal (T8.2) ------------------------------------------------------

    def streak(self, habit: Habit, end: date, max_days: int = 90) -> int:
        """Días seguidos en yes hasta ``end``. Si hoy sigue pendiente, cuenta desde ayer."""
        count, day = 0, end
        for i in range(max_days):
            state = self._state(habit, day)
            if state == "yes":
                count += 1
            elif not (i == 0 and state == "pending"):
                break
            day -= timedelta(days=1)
        return count

    def _state(self, habit: Habit, day: date) -> State:
        return next(s.state for s in self.status(day) if s.habit.key == habit.key)

    def weekly_review(self, start: date, end: date) -> str:
        days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
        rows: list[tuple[Habit, int]] = []
        for habit in self.habits:
            done = sum(1 for d in days if self._state(habit, d) == "yes")
            rows.append((habit, round(100 * done / len(days))))
        lines = ["Habits (% of days · current streak):"]
        for habit, pct in rows:
            lines.append(f"- {habit.label}: {pct}% · {self.streak(habit, end)}d")
        if not rows:
            return ""
        weakest, pct = min(rows, key=lambda r: r[1])
        lines.append(f"Weakest: {weakest.label} ({pct}%)")
        return "\n".join(lines)

    def close_day(self, day: date) -> CloseContribution:
        statuses = self.status(day)
        questions = [
            Reply(s.habit.question or s.habit.label, buttons=[_yes_no_buttons(s.habit)])
            for s in statuses
            if s.state == "pending" and not s.habit.is_auto
        ]
        frontmatter: dict[str, Any] = {s.habit.key: s.state == "yes" for s in statuses}
        done = sum(1 for s in statuses if s.state == "yes")
        frontmatter["habits_done"] = done
        frontmatter["habits_total"] = len(statuses)
        digest_lines = [f"Habits: {done}/{len(statuses)}"]
        for s in statuses:
            answer = {"yes": "yes", "no": "no", "pending": "not answered"}[s.state]
            note = f" ({s.note})" if s.note else ""
            digest_lines.append(f"- {s.habit.label}: {answer}{note}")
        return CloseContribution(
            questions=questions, digest="\n".join(digest_lines), frontmatter=frontmatter
        )


def _yes_no_buttons(habit: Habit) -> list[Button]:
    return [
        Button(f"{habit.label} ✓", f"tracker:check:{habit.key}:yes"),
        Button(f"{habit.label} ✗", f"tracker:check:{habit.key}:no"),
    ]
