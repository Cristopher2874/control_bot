from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from harness.kernel import (
    DayBook,
    DayClosedError,
    Event,
    Intent,
    JsonlEventStore,
    Kernel,
    Module,
    Reply,
    UnknownModuleError,
)
from harness.kernel.config import MissingEnvVarError, load_app_config

TZ = ZoneInfo("America/Mexico_City")
NOW = datetime(2026, 12, 12, 10, 0, tzinfo=TZ)


class Recorder(Module):
    name = "recorder"
    label = "Recorder"

    def handle(self, intent: Intent) -> Reply | None:
        event = self.ctx.event(self.name, "check", intent.key or "x", value=intent.value)
        self.ctx.record(event)
        return Reply("ok")


class Broken(Module):
    name = "broken"
    label = "Broken"

    def on_event(self, event: Event) -> None:
        raise RuntimeError("roto")


class Listener(Module):
    name = "listener"
    label = "Listener"

    def __init__(self, ctx, config) -> None:
        super().__init__(ctx, config)
        self.seen: list[Event] = []

    def on_event(self, event: Event) -> None:
        self.seen.append(event)


REGISTRY: dict[str, type[Module]] = {"recorder": Recorder, "broken": Broken, "listener": Listener}


def make_kernel(tmp_path: Path, modules: list[str]) -> Kernel:
    config_dir = tmp_path / "config"
    config_dir.mkdir(exist_ok=True)
    lista = ", ".join(modules)
    (config_dir / "app.yaml").write_text(
        f'timezone: America/Mexico_City\nday_starts_at: "04:00"\nmodules: [{lista}]\n',
        encoding="utf-8",
    )
    return Kernel.from_config(
        config_dir, registry=REGISTRY, data_dir=tmp_path / "data", clock=lambda: NOW
    )


def make_event(key: str, value: bool | int | str | None = None) -> Event:
    return Event(ts=NOW, day=NOW.date(), module="test", kind="log", key=key, value=value,
                 source="cli")


def test_store_guarda_y_lee_en_orden(tmp_path: Path) -> None:
    store = JsonlEventStore(tmp_path / "days")
    store.append(make_event("gym", True))
    store.append(make_event("mood", 3))

    events = store.read_day(NOW.date())

    assert [e.key for e in events] == ["gym", "mood"]
    assert events[0].value is True  # el bool no se convierte en 1
    assert events[1].value == 3 and not isinstance(events[1].value, bool)
    assert store.read_day(date(2026, 12, 13)) == []


def test_day_for_respeta_day_starts_at(tmp_path: Path) -> None:
    days = DayBook(tmp_path / "state.json", TZ, time(4, 0), JsonlEventStore(tmp_path))

    assert days.day_for(datetime(2026, 12, 12, 3, 59, tzinfo=TZ)) == date(2026, 12, 11)
    assert days.day_for(datetime(2026, 12, 12, 4, 0, tzinfo=TZ)) == date(2026, 12, 12)


def test_dia_cerrado_rechaza_eventos(tmp_path: Path) -> None:
    kernel = make_kernel(tmp_path, ["recorder"])
    kernel.days.set_state(NOW.date(), "closed")

    with pytest.raises(DayClosedError):
        kernel.dispatch(Intent("recorder", "check", "gym", True))

    assert kernel.store.read_day(NOW.date()) == []


def test_modulos_desde_config(tmp_path: Path) -> None:
    kernel = make_kernel(tmp_path, ["recorder"])
    assert list(kernel.modules) == ["recorder"]

    with pytest.raises(UnknownModuleError, match="recorder"):
        make_kernel(tmp_path, ["nope"])


def test_bus_reparte_a_otro_modulo(tmp_path: Path) -> None:
    kernel = make_kernel(tmp_path, ["recorder", "broken", "listener"])

    reply = kernel.dispatch(Intent("recorder", "check", "gym", False))

    listener = kernel.modules["listener"]
    assert isinstance(listener, Listener)
    assert reply is not None and reply.text == "ok"
    assert [e.key for e in listener.seen] == ["gym"]  # le llega aunque "broken" falló antes
    assert len(kernel.store.read_day(NOW.date())) == 1


def test_rutas_de_la_maquina_salen_del_entorno(tmp_path: Path) -> None:
    app = tmp_path / "app.yaml"
    app.write_text(
        "vault_dir: ${HARNESS_VAULT_DIR:-}\n"
        "transcriber:\n"
        "  exe: ${HARNESS_WHISPER_DIR:-models/whisper}/whisper-cli.exe\n"
        "  models_dir: ${HARNESS_WHISPER_DIR:-models/whisper}\n",
        encoding="utf-8",
    )

    machine = {"HARNESS_VAULT_DIR": "D:/vault", "HARNESS_WHISPER_DIR": "E:/w"}
    here = load_app_config(app, env=machine)
    bare = load_app_config(app, env={})

    assert here.vault_dir == Path("D:/vault")
    assert here.transcriber is not None and here.transcriber.exe == Path("E:/w/whisper-cli.exe")
    assert bare.vault_dir is None  # sin variable: sin vault, no una ruta inventada
    assert bare.transcriber is not None and bare.transcriber.models_dir == Path("models/whisper")
    app.write_text("vault_dir: ${HARNESS_VAULT_DIR}\n", encoding="utf-8")
    with pytest.raises(MissingEnvVarError):
        load_app_config(app, env={})
