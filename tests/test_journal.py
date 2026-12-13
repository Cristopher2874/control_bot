from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from harness.kernel import Intent, Kernel
from harness.modules.journal import JournalModule
from harness.modules.tracker import TrackerModule
from harness_telegram.channel import Channel

TZ = ZoneInfo("America/Mexico_City")
NOW = datetime(2026, 12, 12, 10, 0, tzinfo=TZ)
ME = 111
HABITS = "habits:\n  - { key: meals_3, label: 3 meals, auto: { count_log: meal, at_least: 3 } }\n"


@pytest.fixture
def kernel(tmp_path: Path) -> Kernel:
    config_dir = tmp_path / "config"
    config_dir.mkdir()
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
    )


def journal(kernel: Kernel) -> JournalModule:
    module = kernel.modules["journal"]
    assert isinstance(module, JournalModule)
    return module


def test_parse_reglas(kernel: Kernel) -> None:
    j = journal(kernel)
    assert j.parse("Woke up") == Intent("journal", "log", "wake")
    assert j.parse("lunch tacos") == Intent("journal", "log", "meal", note="lunch: tacos")
    assert j.parse("ate oatmeal") == Intent("journal", "log", "meal", note="oatmeal")
    assert j.parse("idea: automate groceries") == Intent(
        "journal", "log", "idea", note="automate groceries"
    )
    assert j.parse("mood 4 tired but ok") == Intent(
        "journal", "log", "mood", 4, note="tired but ok"
    )
    assert j.parse("note: call mom") == Intent("journal", "log", "note", note="call mom")
    assert j.parse("the weather is nice") is None


def test_texto_desconocido_queda_como_nota(kernel: Kernel) -> None:
    channel = Channel(kernel, allowed_chat_id=ME)

    channel.handle_text(ME, "the weather is nice")

    [event] = kernel.store.read_day(NOW.date())
    assert (event.module, event.key, event.note) == ("journal", "note", "the weather is nice")


def test_close_day_pide_animo_si_falta(kernel: Kernel) -> None:
    channel = Channel(kernel, allowed_chat_id=ME)
    channel.handle_text(ME, "🍽 Meal")
    channel.handle_text(ME, "oatmeal")  # nota que llega después de la comida

    contribution = journal(kernel).close_day(NOW.date())

    assert [q.text for q in contribution.questions] == [
        "How was your mood today? (1 = bad, 5 = great)"
    ]
    assert contribution.frontmatter == {"mood": None, "wake": None, "meals": 1}
    assert "Meal (oatmeal)" in contribution.digest

    kernel.dispatch(Intent("journal", "log", "mood", 4))
    assert journal(kernel).close_day(NOW.date()).questions == []


def test_tres_comidas_cumplen_meals_3(kernel: Kernel) -> None:
    for _ in range(3):
        kernel.dispatch(Intent("journal", "meal"))

    tracker = kernel.modules["tracker"]
    assert isinstance(tracker, TrackerModule)
    [status] = tracker.status(NOW.date())
    assert status.state == "yes"
