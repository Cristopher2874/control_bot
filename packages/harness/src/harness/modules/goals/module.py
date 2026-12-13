"""Módulo goals (T11.1): ver el avance de las metas y registrar avances del día.

Las metas viven en el vault y Python solo las lee. Un avance se guarda como evento
``log <id de la meta>``; al cerrar el día, Claude lo pasa al ``## Log`` de la nota.
"""

import re
from datetime import date
from typing import Any

from harness.adapters.vault_reader import Goal, VaultReader, slug
from harness.kernel.events import Event
from harness.kernel.module import CloseContribution, Command, Intent, IntentSpec, Module, Reply

PROGRESS = re.compile(r"^progress\s+(.+?):\s*(.+)$", re.IGNORECASE | re.DOTALL)


class GoalsModule(Module):
    name = "goals"
    label = "Goals"

    def goals(self) -> list[Goal]:
        """Lee el vault en cada consulta: son pocas notas y así nunca queda desactualizado."""
        vault = self.ctx.config.vault_dir
        if vault is None:
            return []
        read = VaultReader(vault).goals()
        self.ctx.trace("goals_read", count=len(read.goals), skipped=len(read.skipped))
        return read.goals

    def active(self) -> list[Goal]:
        return [g for g in self.goals() if g.status == "active"]

    def find(self, name: str) -> Goal | None:
        """Id exacto, luego título sin distinguir mayúsculas, luego el slug de lo escrito."""
        goals = self.goals()
        name = name.strip()
        return (
            next((g for g in goals if g.id == name), None)
            or next((g for g in goals if g.title.casefold() == name.casefold()), None)
            or next((g for g in goals if g.id == slug(name)), None)
        )

    # --- contrato de módulo ---------------------------------------------------------

    def commands(self) -> list[Command]:
        return [Command("show", "🎯 Goals", self.name)]

    def parse(self, text: str) -> Intent | None:
        match = PROGRESS.match(text.strip())
        if not match:
            return None
        name, note = match.groups()
        goal = self.find(name)
        # Una meta que no existe llega igual a handle, que la rechaza con la lista de metas.
        return Intent(self.name, "progress", key=goal.id if goal else name.strip(),
                      note=note.strip())

    def intents(self) -> list[IntentSpec]:
        goals = self.active()
        if not goals:
            return []
        listed = "; ".join(f"{g.id} = {g.title}" for g in goals)
        return [
            IntentSpec(
                self.name,
                "progress",
                tuple(g.id for g in goals),
                "none",
                "The user reports progress on one of their goals; note is what they did. "
                f"Goals: {listed}",
                needs_note=True,
            )
        ]

    def handle(self, intent: Intent) -> Reply | None:
        if intent.action == "show":
            return self._show()
        if intent.action == "progress":
            try:
                goal = self.log_progress(intent)
            except ValueError as error:
                return Reply(str(error))
            return Reply(f"Progress saved: {goal.title} — {intent.note}")
        return None

    def router(self) -> Any:
        from harness.modules.goals.api import build_router  # FastAPI solo si hay web

        return build_router(self)

    # --- acciones -------------------------------------------------------------------

    def log_progress(self, intent: Intent) -> Goal:
        """Valida y guarda un avance. ``ValueError`` si la meta no existe o no hay nota."""
        goal = self.find(intent.key or "")
        if goal is None:
            names = ", ".join(g.title for g in self.active()) or "none found in the vault"
            raise ValueError(f"Unknown goal: {intent.key}. Active goals: {names}.")
        if not intent.note:
            raise ValueError("Empty progress: nothing saved.")
        event = self.ctx.event(self.name, "log", goal.id, note=intent.note,
                               source=intent.source, ts=intent.ts, day=intent.day)
        self.ctx.record(event)
        return goal

    def _show(self) -> Reply:
        if self.ctx.config.vault_dir is None:
            return Reply("No vault configured (HARNESS_VAULT_DIR in .env).")
        goals = self.active()
        if not goals:
            return Reply("No active goals in Projects/.")
        lines = ["Goals"] + [f"{g.title} · {g.done}/{g.total} · {g.percent}%" for g in goals]
        return Reply("\n".join(lines))

    # --- cierre ---------------------------------------------------------------------

    def progress(self, day: date) -> list[Event]:
        events = [e for e in self.ctx.store.read_day(day) if e.module == self.name and e.note]
        return sorted(events, key=lambda e: e.ts)

    def close_day(self, day: date) -> CloseContribution:
        events = self.progress(day)
        if not events:
            return CloseContribution()
        by_id = {g.id: g for g in self.goals()}
        grouped: dict[str, list[str]] = {}
        for e in events:
            grouped.setdefault(e.key, []).append(e.note or "")
        lines = [
            "Goal progress:",
            f"Add each item to the `## Log` section of its goal note, as `- [[{day}]]: ...`. "
            "Tick a milestone only if I explicitly said I finished it.",
        ]
        for goal_id, notes in grouped.items():
            goal = by_id.get(goal_id)
            where = f"{goal.title} (`{goal.path.as_posix()}`)" if goal else goal_id
            lines.append(f"- {where}:")
            lines += [f"  - {note}" for note in notes]
        return CloseContribution(digest="\n".join(lines))
