import threading
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from harness.kernel import Intent, Kernel
from harness.kernel.closing import DayCloser
from harness.kernel.vault_watch import wait_for_change
from harness.modules.journal import JournalModule
from harness.modules.tracker import TrackerModule
from harness.ports import AssistantResult
from harness_telegram.channel import Channel

TZ = ZoneInfo("America/Mexico_City")
NOW = datetime(2026, 12, 12, 22, 0, tzinfo=TZ)
TODAY = NOW.date()
ME = 111
HABITS = 'habits:\n  - { key: gym, label: Gym, question: "Did you go to the gym?" }\n'
TEMPLATE = "Close $day\n---\n$frontmatter\n---\n$digests\n"


class FakeAssistant:
    name = "fake"

    def __init__(self, ok: bool = True) -> None:
        self.ok = ok
        self.prompts: list[str] = []

    def send(self, prompt: str, expect_reply: bool = False) -> AssistantResult:
        self.prompts.append(prompt)
        return AssistantResult(ok=True) if self.ok else AssistantResult(ok=False, error="boom")


def make_kernel(tmp_path: Path, assistant: FakeAssistant) -> Kernel:
    config_dir = tmp_path / "config"
    (config_dir / "prompts").mkdir(parents=True)
    (config_dir / "prompts" / "close_day.md").write_text(TEMPLATE, encoding="utf-8")
    habits_file = config_dir / "habits.yaml"
    habits_file.write_text(HABITS, encoding="utf-8")
    (config_dir / "app.yaml").write_text(
        "modules: [tracker, journal]\n"
        f"module_config: {{ tracker: {{ habits_file: '{habits_file.as_posix()}' }} }}\n",
        encoding="utf-8",
    )
    return Kernel.from_config(
        config_dir,
        registry={"tracker": TrackerModule, "journal": JournalModule},
        data_dir=tmp_path / "data",
        clock=lambda: NOW,
        assistant=assistant,
    )


def closer(kernel: Kernel) -> DayCloser:
    assert kernel.closer is not None
    return kernel.closer


@pytest.fixture
def fake() -> FakeAssistant:
    return FakeAssistant()


def test_no_cierra_con_preguntas_pendientes(tmp_path: Path, fake: FakeAssistant) -> None:
    kernel = make_kernel(tmp_path, fake)

    step = closer(kernel).step(TODAY)

    assert not step.closed
    assert "Did you go to the gym?" in step.reply.text
    assert fake.prompts == []
    assert kernel.days.state(TODAY) == "open"


def test_cierre_completo(tmp_path: Path, fake: FakeAssistant) -> None:
    kernel = make_kernel(tmp_path, fake)
    kernel.dispatch(Intent("tracker", "check", "gym", True))
    kernel.dispatch(Intent("journal", "log", "mood", 4, note="good day"))

    step = closer(kernel).step(TODAY)

    assert step.closed
    [prompt] = fake.prompts
    assert "gym: true" in prompt and "mood: 4" in prompt
    assert "Habits: 1/1" in prompt and "Mood 4/5 (good day)" in prompt
    assert (tmp_path / "data" / "outbox" / "2026-12-12-close.md").read_text("utf-8") == prompt
    assert kernel.days.state(TODAY) == "closed"


def test_fallo_del_assistant_deja_el_dia_abierto(tmp_path: Path) -> None:
    kernel = make_kernel(tmp_path, FakeAssistant(ok=False))
    kernel.dispatch(Intent("tracker", "check", "gym", False))
    kernel.dispatch(Intent("journal", "log", "mood", 2))

    step = closer(kernel).step(TODAY)

    assert not step.closed
    assert "boom" in step.reply.text and "2026-12-12-close.md" in step.reply.text
    assert (tmp_path / "data" / "outbox" / "2026-12-12-close.md").exists()
    assert kernel.days.state(TODAY) == "open"


def test_cierra_primero_el_dia_mas_viejo(tmp_path: Path, fake: FakeAssistant) -> None:
    kernel = make_kernel(tmp_path, fake)
    yesterday = NOW - timedelta(days=1)
    kernel.record(kernel.ctx.event("journal", "log", "meal", ts=yesterday))
    kernel.record(kernel.ctx.event("journal", "log", "meal"))

    assert closer(kernel).target_day() == yesterday.date()


def test_cierre_desde_el_canal_pregunta_y_cierra(tmp_path: Path, fake: FakeAssistant) -> None:
    kernel = make_kernel(tmp_path, fake)
    channel = Channel(kernel, allowed_chat_id=ME)

    first = channel.handle_text(ME, "🌙 Close day")
    assert first is not None and "Did you go to the gym?" in first.text
    gym_no = first.buttons[0][1].data

    second = channel.handle_callback(ME, gym_no)
    assert second is not None and "mood" in second.text.lower()

    channel.handle_callback(ME, "journal:log:mood:3")
    last = channel.handle_text(ME, "/skip")  # no quiero nota para el ánimo

    assert last is not None and "Day closed" in last.text
    assert kernel.days.state(TODAY) == "closed"
    late = channel.handle_text(ME, "gym yes")  # un día cerrado ya no acepta eventos
    assert late is not None and late.text == "That day is already closed."


def test_aviso_cuando_claude_escribe_la_daily(tmp_path: Path) -> None:
    daily = tmp_path / "2026-12-12.md"
    threading.Timer(0.2, lambda: daily.write_text("# day", encoding="utf-8")).start()

    assert wait_for_change(daily, None, timeout_s=3, interval_s=0.05, settle_s=0.1)
    before = daily.stat().st_mtime
    assert not wait_for_change(daily, before, timeout_s=0.3, interval_s=0.05, settle_s=0.1)
