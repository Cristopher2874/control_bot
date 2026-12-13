from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from harness.kernel import Button, Intent, Kernel
from harness.modules.journal import JournalModule
from harness.modules.tracker import TrackerModule

TZ = ZoneInfo("America/Mexico_City")
SAT = date(2026, 12, 12)
HABITS = (
    'habits:\n  - { key: gym, label: Gym, question: "Did you go to the gym?", ask_at: "21:00" }\n'
)


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 12, 10, 0, tzinfo=TZ)

    def at(self, day: date, hour: int, minute: int = 0) -> None:
        self.now = datetime(day.year, day.month, day.day, hour, minute, tzinfo=TZ)


class FakeNotifier:
    def __init__(self) -> None:
        self.sent: list[str] = []

    def send(self, text: str, buttons: list[list[Button]] | None = None) -> None:
        self.sent.append(text)

    def any(self, fragment: str) -> bool:
        return any(fragment in text for text in self.sent)


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def notifier() -> FakeNotifier:
    return FakeNotifier()


@pytest.fixture
def start(tmp_path: Path, clock: Clock, notifier: FakeNotifier):
    """Arranca (o reinicia) el kernel sobre los mismos datos."""
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    habits_file = config_dir / "habits.yaml"
    habits_file.write_text(HABITS, encoding="utf-8")
    (config_dir / "app.yaml").write_text(
        "modules: [tracker, journal]\n"
        f"module_config: {{ tracker: {{ habits_file: '{habits_file.as_posix()}' }} }}\n",
        encoding="utf-8",
    )

    def _start() -> Kernel:
        kernel = Kernel.from_config(
            config_dir,
            registry={"tracker": TrackerModule, "journal": JournalModule},
            data_dir=tmp_path / "data",
            clock=lambda: clock.now,
        )
        kernel.ctx.notifier = notifier
        return kernel

    return _start


def tick(kernel: Kernel) -> list[str]:
    assert kernel.scheduler is not None
    return kernel.scheduler.tick()


def test_job_corre_una_vez_por_dia_y_no_repite_tras_reinicio(start, clock, notifier) -> None:
    kernel = start()
    clock.at(SAT, 21, 0)

    assert "tracker.ask.gym" in tick(kernel)
    assert "tracker.ask.gym" not in tick(kernel)
    assert "tracker.ask.gym" not in tick(start())  # reinicio: lee scheduler.json
    assert notifier.sent.count("Did you go to the gym?") == 1

    clock.at(SAT + timedelta(days=1), 21, 0)
    assert "tracker.ask.gym" in tick(kernel)


def test_pregunta_solo_si_el_habito_sigue_pendiente(start, clock, notifier) -> None:
    kernel = start()
    kernel.dispatch(Intent("tracker", "check", "gym", True))
    clock.at(SAT, 21, 0)

    tick(kernel)

    assert not notifier.any("gym")


def test_alerta_no_sale_si_el_dia_esta_cerrado(start, clock, notifier) -> None:
    kernel = start()
    kernel.days.set_state(SAT, "closed")
    clock.at(SAT, 23, 0)

    tick(kernel)

    assert not notifier.any("haven't closed")


def test_posponer_y_ofrecer_cierre_al_despertar(start, clock, notifier) -> None:
    kernel = start()
    kernel.dispatch(Intent("journal", "log", "meal"))
    clock.at(SAT, 23, 0)
    tick(kernel)
    assert notifier.any("You haven't closed today.")

    kernel.dispatch(Intent("day", "postpone"))
    clock.at(SAT, 23, 30)
    tick(kernel)
    assert notifier.sent.count("You haven't closed today.") == 1  # sin más alertas esa noche

    clock.at(SAT + timedelta(days=1), 7, 0)
    kernel.dispatch(Intent("journal", "wake"))

    assert notifier.any("Yesterday is still open.")
    assert kernel.days.unclosed_days()[0] == SAT  # el día pospuesto no se perdió
    assert len(kernel.store.read_day(SAT)) == 1


def test_revision_semanal_calcula_rachas(start, clock, notifier) -> None:
    kernel = start()
    sunday = SAT + timedelta(days=1)
    for day, went in [(SAT - timedelta(days=1), False), (SAT - timedelta(days=2), True)]:
        kernel.record(kernel.ctx.event("tracker", "check", "gym", value=went, day=day))
    for day in (SAT, sunday):
        kernel.record(kernel.ctx.event("tracker", "check", "gym", value=True, day=day))
    clock.at(sunday, 20, 0)

    tick(kernel)

    review = next(text for text in notifier.sent if text.startswith("📊 Week"))
    assert "- Gym: 43% · 2d" in review  # 3 de 7 días; racha de sábado y domingo
    assert "Weakest: Gym (43%)" in review
