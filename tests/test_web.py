from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from harness.kernel import Kernel
from harness.modules.journal import JournalModule
from harness.modules.tracker import TrackerModule
from harness_web.main import create_app

TZ = ZoneInfo("America/Mexico_City")
SAT = date(2026, 12, 12)
HABITS = (
    "habits:\n"
    '  - { key: gym, label: Gym, question: "Gym?" }\n'
    '  - { key: reading, label: Reading, question: "Read?" }\n'
)
REGISTRY = {"tracker": TrackerModule, "journal": JournalModule}


@pytest.fixture
def make(tmp_path: Path):
    """Arma la app web sobre un kernel con los módulos dados y datos temporales."""

    def _make(modules: str = "[tracker, journal]") -> tuple[Kernel, TestClient]:
        config_dir = tmp_path / "config"
        config_dir.mkdir(exist_ok=True)
        habits_file = config_dir / "habits.yaml"
        habits_file.write_text(HABITS, encoding="utf-8")
        (config_dir / "app.yaml").write_text(
            f"modules: {modules}\n"
            f"module_config: {{ tracker: {{ habits_file: '{habits_file.as_posix()}' }} }}\n",
            encoding="utf-8",
        )
        kernel = Kernel.from_config(
            config_dir, REGISTRY, data_dir=tmp_path / "data",
            clock=lambda: datetime(2026, 12, 12, 18, 0, tzinfo=TZ),
        )
        return kernel, TestClient(create_app(kernel))

    return _make


def test_modules_solo_activos(make) -> None:
    _, client = make("[tracker]")

    assert client.get("/api/modules").json() == [{"name": "tracker", "label": "Habits"}]
    assert client.get("/api/tracker/today").status_code == 200
    assert client.get("/api/journal/day").status_code == 404


def test_heatmap_calcula_ratio(make) -> None:
    _, client = make()
    client.post("/api/tracker/check", json={"key": "gym", "value": True})

    days = client.get("/api/tracker/heatmap", params={"start": "2026-12-11", "end": "2026-12-12"})

    assert days.json() == [
        {"day": "2026-12-11", "done": 0, "total": 2, "ratio": 0.0},
        {"day": "2026-12-12", "done": 1, "total": 2, "ratio": 0.5},
    ]


def test_post_check_guarda_con_source_web(make) -> None:
    kernel, client = make()

    response = client.post("/api/tracker/check", json={"key": "reading", "value": False})

    assert response.status_code == 200
    [event] = kernel.store.read_day(SAT)
    assert (event.key, event.value, event.source) == ("reading", False, "web")
    # Un hábito inexistente se rechaza con la misma validación que Telegram.
    unknown = client.post("/api/tracker/check", json={"key": "nope", "value": True})
    assert unknown.status_code == 422


def test_dia_cerrado_da_409(make) -> None:
    kernel, client = make()
    kernel.days.set_state(SAT, "closed")

    check = client.post("/api/tracker/check", json={"key": "gym", "value": True})
    log = client.post("/api/journal/log", json={"key": "mood", "value": 4})

    assert (check.status_code, log.status_code) == (409, 409)
    assert kernel.store.read_day(SAT) == []
    assert client.get(f"/api/day/{SAT}").json() == {"day": "2026-12-12", "state": "closed"}
