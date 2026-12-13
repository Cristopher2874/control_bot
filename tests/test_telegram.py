from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from harness.kernel import Command, Intent, Kernel, Module, Reply
from harness.modules.tracker import TrackerModule
from harness_telegram.channel import Channel, build_keyboard, parse_callback

TZ = ZoneInfo("America/Mexico_City")
NOW = datetime(2026, 12, 12, 10, 0, tzinfo=TZ)
ME, STRANGER = 111, 222
HABITS = 'habits:\n  - { key: gym, label: Gym, question: "Did you go to the gym?" }\n'


class IdeaModule(Module):
    """Módulo de prueba: un botón que pide texto y luego lo guarda como nota."""

    name = "ideas"
    label = "Ideas"

    def commands(self) -> list[Command]:
        return [Command("ask", "💡 Idea", self.name)]

    def handle(self, intent: Intent) -> Reply | None:
        if intent.action == "ask":
            return Reply("Idea?", awaiting=Intent(self.name, "save"))
        event = self.ctx.event(self.name, "log", "idea", note=intent.note, source=intent.source)
        self.ctx.record(event)
        return Reply("Saved.")


def make_kernel(tmp_path: Path, modules: list[str]) -> Kernel:
    config_dir = tmp_path / "config"
    config_dir.mkdir(exist_ok=True)
    habits_file = config_dir / "habits.yaml"
    habits_file.write_text(HABITS, encoding="utf-8")
    (config_dir / "app.yaml").write_text(
        f"modules: [{', '.join(modules)}]\n"
        f"module_config: {{ tracker: {{ habits_file: '{habits_file.as_posix()}' }} }}\n",
        encoding="utf-8",
    )
    return Kernel.from_config(
        config_dir,
        registry={"tracker": TrackerModule, "ideas": IdeaModule},
        data_dir=tmp_path / "data",
        clock=lambda: NOW,
    )


@pytest.fixture
def channel(tmp_path: Path) -> Channel:
    return Channel(make_kernel(tmp_path, ["tracker", "ideas"]), allowed_chat_id=ME)


def test_chat_no_autorizado_no_crea_eventos(channel: Channel) -> None:
    assert channel.handle_text(STRANGER, "gym yes") is None
    assert channel.handle_callback(STRANGER, "tracker:check:gym:yes") is None
    assert channel.kernel.store.read_day(NOW.date()) == []


def test_teclado_sale_de_modulos_activos(tmp_path: Path) -> None:
    with_tracker = make_kernel(tmp_path, ["tracker", "ideas"])
    assert build_keyboard(with_tracker.commands()) == [["✅ Habits", "💡 Idea"]]

    without_tracker = make_kernel(tmp_path, ["ideas"])
    assert build_keyboard(without_tracker.commands()) == [["💡 Idea"]]


def test_boton_habits_muestra_pendientes_y_guarda_respuesta(channel: Channel) -> None:
    reply = channel.handle_text(ME, "✅ Habits")

    assert reply is not None and "Gym" in reply.text
    [[yes, no]] = reply.buttons
    assert no.data == "tracker:check:gym:no"

    channel.handle_callback(ME, no.data)
    [event] = channel.kernel.store.read_day(NOW.date())
    assert (event.key, event.value, event.source) == ("gym", False, "telegram")


def test_callback_a_intent() -> None:
    assert parse_callback("tracker:check:gym:no") == Intent(
        "tracker", "check", "gym", False, source="telegram"
    )
    assert parse_callback("journal:log:mood:3").value == 3


def test_awaiting_completa_la_nota(channel: Channel) -> None:
    assert channel.handle_text(ME, "💡 Idea") == Reply("Idea?", awaiting=Intent("ideas", "save"))

    reply = channel.handle_text(ME, "automate grocery list")

    assert reply == Reply("Saved.")
    [event] = channel.kernel.store.read_day(NOW.date())
    assert (event.key, event.note, event.source) == ("idea", "automate grocery list", "telegram")
