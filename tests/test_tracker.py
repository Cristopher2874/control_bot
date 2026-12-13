from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from harness.kernel import Intent, Kernel
from harness.modules.tracker import Habit, TrackerModule
from pydantic import ValidationError

TZ = ZoneInfo("America/Mexico_City")
NOW = datetime(2026, 12, 12, 10, 0, tzinfo=TZ)
HABITS = """
habits:
  - { key: meals_3, label: 3 meals, auto: { count_log: meal, at_least: 3 } }
  - { key: gym, label: Gym, question: "Did you go to the gym?", ask_at: "21:00" }
  - { key: reading, label: Reading, question: "Did you read today?" }
"""


@pytest.fixture
def kernel(tmp_path: Path) -> Kernel:
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    habits_file = config_dir / "habits.yaml"
    habits_file.write_text(HABITS, encoding="utf-8")
    (config_dir / "app.yaml").write_text(
        "modules: [tracker]\n"
        f"module_config: {{ tracker: {{ habits_file: '{habits_file.as_posix()}' }} }}\n",
        encoding="utf-8",
    )
    return Kernel.from_config(
        config_dir, registry={"tracker": TrackerModule}, data_dir=tmp_path / "data",
        clock=lambda: NOW,
    )


def tracker(kernel: Kernel) -> TrackerModule:
    module = kernel.modules["tracker"]
    assert isinstance(module, TrackerModule)
    return module


def state_of(kernel: Kernel, key: str) -> str:
    return next(s.state for s in tracker(kernel).status(NOW.date()) if s.habit.key == key)


def test_auto_meals_3_con_tres_comidas(kernel: Kernel) -> None:
    for _ in range(2):
        kernel.record(kernel.ctx.event("journal", "log", "meal"))
    assert state_of(kernel, "meals_3") == "pending"

    kernel.record(kernel.ctx.event("journal", "log", "meal"))
    assert state_of(kernel, "meals_3") == "yes"


def test_gana_la_ultima_respuesta(kernel: Kernel) -> None:
    kernel.dispatch(Intent("tracker", "check", "gym", True))
    kernel.dispatch(Intent("tracker", "check", "gym", False, note="stayed with friends"))

    status = next(s for s in tracker(kernel).status(NOW.date()) if s.habit.key == "gym")
    assert status.state == "no"
    assert status.note == "stayed with friends"


def test_parse_check(kernel: Kernel) -> None:
    intent = kernel.interpret("Gym no stayed with friends")

    assert intent == Intent("tracker", "check", "gym", False, note="stayed with friends")
    assert kernel.interpret("reading yes") == Intent("tracker", "check", "reading", True)
    assert kernel.interpret("had a great lunch") is None
    assert kernel.interpret("3 meals yes") is None  # los hábitos auto no se responden


def test_close_day_pregunta_pendientes_y_cuenta(kernel: Kernel) -> None:
    kernel.dispatch(Intent("tracker", "check", "gym", True))

    contribution = tracker(kernel).close_day(NOW.date())

    assert [q.text for q in contribution.questions] == ["Did you read today?"]
    assert contribution.frontmatter == {
        "meals_3": False,
        "gym": True,
        "reading": False,
        "habits_done": 1,
        "habits_total": 3,
    }


def test_habito_con_question_y_auto_falla() -> None:
    with pytest.raises(ValidationError):
        Habit.model_validate(
            {
                "key": "x", "label": "X", "question": "?",
                "auto": {"count_log": "meal", "at_least": 1},
            }
        )
