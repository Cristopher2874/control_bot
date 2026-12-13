"""Módulo tracker: hábitos de sí o no, su estado del día y su aporte al cierre."""

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Literal

from harness.kernel.module import (
    Button,
    CloseContribution,
    Command,
    Ctx,
    Intent,
    Module,
    Reply,
)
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

    def handle(self, intent: Intent) -> Reply | None:
        if intent.action == "show":
            return self._show()
        if intent.action == "check":
            return self._check(intent)
        return None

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

    def _check(self, intent: Intent) -> Reply:
        habit = self._by_key.get(intent.key or "")
        if habit is None:
            return Reply(f"Unknown habit: {intent.key}")
        if habit.is_auto:
            return Reply(f"{habit.label} is calculated automatically.")
        if not isinstance(intent.value, bool):
            return Reply(f"{habit.label}: answer yes or no.")
        event = self.ctx.event(
            self.name, "check", habit.key, value=intent.value, note=intent.note,
            source=intent.source, ts=intent.ts, day=intent.day,
        )
        self.ctx.record(event)
        done, total = self.score(event.day)
        mark = "✓" if intent.value else "✗"
        note = f" ({intent.note})" if intent.note else ""
        return Reply(f"Saved: {habit.label} {mark}{note} · {done}/{total}")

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
