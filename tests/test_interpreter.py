import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from harness.adapters import OllamaInterpreter, RulesInterpreter
from harness.config import ModelProfile, Settings, load_profiles
from harness.kernel import Intent, Kernel
from harness.models import FakeProvider, OllamaProvider
from harness.modules import AVAILABLE
from harness_telegram.channel import Channel

TZ = ZoneInfo("America/Mexico_City")
NOW = datetime(2026, 12, 12, 10, 0, tzinfo=TZ)
ME = 111
REPO_CONFIG = Path(__file__).parents[1] / "config"
PROFILE = ModelProfile(name="fast", model="fake", locality="local")


@pytest.fixture
def kernel(tmp_path: Path) -> Kernel:
    habits = (REPO_CONFIG / "habits.yaml").as_posix()
    (tmp_path / "app.yaml").write_text(
        "modules: [tracker, journal]\n"
        f"module_config: {{ tracker: {{ habits_file: '{habits}' }} }}\n",
        encoding="utf-8",
    )
    return Kernel.from_config(
        tmp_path, registry=AVAILABLE, data_dir=tmp_path / "data", clock=lambda: NOW
    )


def with_model(kernel: Kernel, *answers: dict[str, object] | str) -> None:
    fake = FakeProvider([a if isinstance(a, str) else json.dumps(a) for a in answers])
    kernel.interpreters = [RulesInterpreter(kernel.modules), OllamaInterpreter(fake, PROFILE)]


def test_json_invalido_pasa_al_siguiente(kernel: Kernel) -> None:
    meal = {"module": "journal", "action": "log", "key": "meal", "note": "tacos"}
    broken = OllamaInterpreter(FakeProvider(["not json"]), PROFILE)
    good = OllamaInterpreter(FakeProvider([json.dumps(meal)]), PROFILE)
    kernel.interpreters = [broken, good]

    assert kernel.interpret("had tacos") == Intent("journal", "log", "meal", note="tacos")


def test_key_inexistente_se_rechaza(kernel: Kernel) -> None:
    with_model(kernel, {"module": "tracker", "action": "check", "key": "swimming", "value": True})

    assert kernel.interpret("went swimming") is None
    assert kernel.store.read_day(NOW.date()) == []


def test_salida_valida_se_guarda(kernel: Kernel) -> None:
    with_model(
        kernel,
        {"module": "tracker", "action": "check", "key": "gym", "value": False, "note": "too tired"},
    )

    reply = Channel(kernel, ME).handle_text(ME, "skipped gym, too tired")

    assert reply is not None and reply.text.startswith("Saved: Gym ✗ (too tired)")
    [event] = kernel.store.read_day(NOW.date())
    assert (event.key, event.value, event.note) == ("gym", False, "too tired")


@pytest.mark.ollama
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("I had a late lunch, tacos", ("journal", "meal", None)),
        ("had some chicken and rice just now", ("journal", "meal", None)),
        ("skipped the gym, too tired", ("tracker", "gym", False)),
        ("finally read a whole chapter tonight", ("tracker", "reading", True)),
        ("did my french writing practice", ("tracker", "french_writing", True)),
        ("went to bed at 1am last night", ("tracker", "slept_by_22", False)),
        ("just got out of bed", ("journal", "wake", None)),
        ("the bus was painted a weird green today", None),
    ],
)
def test_frases_reales(
    kernel: Kernel, text: str, expected: tuple[str, str, bool | None] | None
) -> None:
    profile = load_profiles(REPO_CONFIG / "models.yaml")["fast"]
    kernel.interpreters = [OllamaInterpreter(OllamaProvider(Settings()), profile)]

    intent = kernel.interpret(text)

    got = None if intent is None else (intent.module, intent.key, intent.value)
    assert got == expected
