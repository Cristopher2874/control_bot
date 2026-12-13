"""Cerrar el día: responder lo pendiente, armar el prompt y mandarlo al Assistant.

No guarda estado propio: cada paso recalcula las preguntas desde los eventos. Responder una
pregunta es un intent normal que guarda un evento; el siguiente paso ya no la verá.
"""

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from string import Template
from typing import TYPE_CHECKING, Any

import yaml

from harness.kernel.assist import ask_assistant
from harness.kernel.module import Reply
from harness.kernel.vault_watch import WATCH_MINUTES, mtime, watch_in_background
from harness.ports.assistant import Assistant

if TYPE_CHECKING:
    from harness.kernel.app import Kernel


@dataclass(frozen=True)
class CloseStep:
    """Resultado de un paso: la respuesta para el usuario y si el día ya quedó cerrado."""

    day: date
    reply: Reply
    closed: bool = False


class DayCloser:
    def __init__(
        self,
        kernel: "Kernel",
        assistant: Assistant,
        template: Path,
        outbox_dir: Path,
        vault_dir: Path | None = None,
    ) -> None:
        self.kernel = kernel
        self.vault_dir = vault_dir
        self.assistant = assistant
        self.template = template
        self.outbox_dir = outbox_dir

    def target_day(self) -> date:
        """El día sin cerrar más viejo; si no hay ninguno, hoy."""
        unclosed = self.kernel.days.unclosed_days()
        return unclosed[0] if unclosed else self.kernel.days.today()

    def pending_questions(self, day: date) -> list[Reply]:
        return [
            q for m in self.kernel.modules.values() for q in m.close_day(day).questions
        ]

    def build_prompt(self, day: date) -> str:
        frontmatter: dict[str, Any] = {}
        digests: list[str] = []
        for module in self.kernel.modules.values():
            contribution = module.close_day(day)
            frontmatter.update(contribution.frontmatter)
            if contribution.digest:
                digests.append(contribution.digest)
        yaml_block = yaml.safe_dump(frontmatter, sort_keys=False, allow_unicode=True).strip()
        text = self.template.read_text(encoding="utf-8")
        return Template(text).safe_substitute(
            day=day.isoformat(), frontmatter=yaml_block, digests="\n\n".join(digests)
        )

    def save_outbox(self, day: date, prompt: str) -> Path:
        self.outbox_dir.mkdir(parents=True, exist_ok=True)
        path = self.outbox_dir / f"{day.isoformat()}-close.md"
        path.write_text(prompt, encoding="utf-8")
        return path

    def step(self, day: date | None = None) -> CloseStep:
        """Un paso del cierre: la siguiente pregunta o, si no queda ninguna, cerrar."""
        day = day or self.target_day()
        if self.kernel.days.state(day) == "closed":
            return CloseStep(day, Reply(f"{day:%a %d %b} is already closed."), closed=True)
        questions = self.pending_questions(day)
        self.kernel.trace("close_started", day=day.isoformat(), pending=len(questions))
        if questions:
            first = questions[0]
            header = f"🌙 Closing {day:%a %d %b} · {len(questions)} left"
            return CloseStep(day, Reply(f"{header}\n\n{first.text}", buttons=first.buttons))
        return self._send(day)

    def preview(self, day: date | None = None) -> tuple[Path, list[Reply]]:
        """Arma y guarda el prompt sin mandarlo ni cerrar el día (``harness close --dry-run``)."""
        day = day or self.target_day()
        return self.save_outbox(day, self.build_prompt(day)), self.pending_questions(day)

    def _send(self, day: date) -> CloseStep:
        prompt = self.build_prompt(day)
        path = self.save_outbox(day, prompt)  # siempre antes de enviar
        daily = self.vault_dir / "Daily" / f"{day.isoformat()}.md" if self.vault_dir else None
        before = mtime(daily) if daily else None
        result = ask_assistant(self.assistant, prompt, self.kernel.trace, expect_reply=True)
        if not (result.ok or result.sent):
            text = f"Could not send to the assistant: {result.error}\nPrompt saved at {path}"
            return CloseStep(day, Reply(text))
        self.kernel.days.set_state(day, "closed")
        if result.ok and result.text:
            lines = [line for line in result.text.splitlines() if line.strip()]
            confirmation = f"\n{lines[-1].strip()}" if lines else ""
            text = f"Day closed{self._score(day)} · written by Claude{confirmation}"
            return CloseStep(day, Reply(text), closed=True)
        # Enviado, pero sin respuesta: se vigila si la daily cambia (T8.2).
        text = f"Day closed{self._score(day)} · sent (no confirmation)"
        notifier = self.kernel.ctx.notifier
        if daily is not None and notifier is not None:
            watch_in_background(daily, before, lambda ok: notifier.send(_written(day, ok)))
            text += ". I'll tell you when the daily is written."
        return CloseStep(day, Reply(text), closed=True)

    def _score(self, day: date) -> str:
        frontmatter: dict[str, Any] = {}
        for module in self.kernel.modules.values():
            frontmatter.update(module.close_day(day).frontmatter)
        done, total = frontmatter.get("habits_done"), frontmatter.get("habits_total")
        return f" · {done}/{total}" if done is not None and total else ""


def _written(day: date, ok: bool) -> str:
    if ok:
        return f"📓 Daily for {day:%a %d %b} is written in Obsidian."
    return (
        f"⚠️ The daily for {day:%a %d %b} hasn't changed after {WATCH_MINUTES} min. "
        "Check Claude Desktop."
    )
