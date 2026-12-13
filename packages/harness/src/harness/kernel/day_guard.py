"""Lo que el kernel hace para que el día se cierre: alerta, posponer, mañana y semana.

Es el pseudo-módulo ``day``: atiende ``day:snooze``, ``day:postpone`` y ``day:later``
(``day:close`` lo atiende ``DayCloser``) y aporta sus propios jobs al scheduler.
"""

from datetime import date, timedelta
from typing import TYPE_CHECKING

from harness.kernel.events import Event
from harness.kernel.module import Button, Intent, Reply
from harness.kernel.scheduler import Job

if TYPE_CHECKING:
    from harness.kernel.app import Kernel

CLOSE_ALERT = "day.close_alert"
MORNING = "day.morning"
WEEKLY = "day.weekly_review"
SUNDAY = 6

CLOSE_NOW = Button("Close now", "day:close")


class DayGuard:
    def __init__(self, kernel: "Kernel") -> None:
        self.kernel = kernel

    def jobs(self) -> list[Job]:
        cfg = self.kernel.config
        return [
            Job(CLOSE_ALERT, cfg.close_alert_at, self.close_alert),
            Job(MORNING, cfg.morning_at, self.offer_old_days),
            Job(WEEKLY, cfg.weekly_review_at, self.weekly_review, frozenset({SUNDAY})),
        ]

    def _notify(self, text: str, buttons: list[list[Button]] | None = None) -> None:
        notifier = self.kernel.ctx.notifier
        if notifier is not None:
            notifier.send(text, buttons or [])

    # --- jobs -----------------------------------------------------------------------

    def close_alert(self) -> None:
        today = self.kernel.days.today()
        if self.kernel.days.state(today) != "open":
            return  # ya cerrado o pospuesto: no molestar
        self._notify(
            "You haven't closed today.",
            [
                [CLOSE_NOW],
                [Button("Remind me in 1h", "day:snooze")],
                [Button("Tomorrow morning", "day:postpone")],
            ],
        )

    def old_days(self) -> list[date]:
        today = self.kernel.days.today()
        return [d for d in self.kernel.days.unclosed_days() if d < today]

    def offer_old_days(self) -> None:
        old = self.old_days()
        if not old:
            return
        yesterday = self.kernel.days.today() - timedelta(days=1)
        name = "Yesterday" if old[0] == yesterday else f"{old[0]:%a %d %b}"
        more = f" (+{len(old) - 1} more)" if len(old) > 1 else ""
        self._notify(
            f"{name} is still open{more}.", [[CLOSE_NOW, Button("Later", "day:later")]]
        )

    def weekly_review(self) -> None:
        end = self.kernel.days.today()
        start = end - timedelta(days=6)
        sections = [m.weekly_review(start, end) for m in self.kernel.modules.values()]
        body = "\n\n".join(s for s in sections if s)
        self._notify(f"📊 Week {start:%d %b} – {end:%d %b}\n\n{body or 'Nothing logged.'}")

    # --- eventos e intents ----------------------------------------------------------

    def on_event(self, event: Event) -> None:
        """Al despertar, si quedó un día abierto, ofrece cerrarlo (y ya no a ``morning_at``)."""
        if (event.module, event.key) != ("journal", "wake"):
            return
        scheduler = self.kernel.scheduler
        if scheduler is None or scheduler.ran_today(MORNING) or not self.old_days():
            return
        scheduler.mark_ran(MORNING)
        self.offer_old_days()

    def handle(self, intent: Intent) -> Reply | None:
        self.kernel.trace("close_alert", action=intent.action)
        scheduler = self.kernel.scheduler
        today = self.kernel.days.today()
        match intent.action:
            case "snooze" if scheduler is not None:
                until = scheduler.snooze(CLOSE_ALERT, self.kernel.config.snooze_minutes)
                return Reply(f"OK, I'll remind you at {until:%H:%M}.")
            case "postpone":
                self.kernel.days.set_state(today, "postponed")
                if scheduler is not None:
                    scheduler.cancel_snooze(CLOSE_ALERT)
                return Reply("OK. I'll offer to close it when you wake up.")
            case "later":
                return Reply("OK. Tap 🌙 Close day when you're ready.")
            case "close":
                return Reply("Closing is not available.")
        return None
