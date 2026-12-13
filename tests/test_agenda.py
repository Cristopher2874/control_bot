from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from harness.adapters.claude_desktop_gui import INSTRUCTION, ClaudeDesktopGuiAssistant
from harness.kernel import Button, Intent, Kernel
from harness.kernel.config import AssistantGuiConfig
from harness.modules.agenda import AgendaModule
from harness.modules.tracker import TrackerModule
from harness.ports import AssistantResult

TZ = ZoneInfo("America/Mexico_City")
NOW = datetime(2026, 12, 12, 18, 0, tzinfo=TZ)
HABITS = """
habits:
  - { key: gym, label: Gym, question: "Gym?", reschedule: true }
  - { key: reading, label: Reading, question: "Read?" }
"""


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0

    def sleep(self, seconds: float) -> None:
        self.t += seconds

    def now(self) -> float:
        return self.t


class FakeGui:
    FAILSAFE = False

    def __init__(self) -> None:
        self.keys: list[tuple[str, ...]] = []

    def hotkey(self, *keys: str) -> None:
        self.keys.append(keys)

    def write(self, text: str, interval: float = 0) -> None: ...

    def press(self, key: str) -> None: ...

    def size(self) -> tuple[int, int]:
        return 1920, 1080

    def moveTo(self, x: int, y: int, duration: float = 0) -> None:  # mismo nombre que pyautogui
        self.keys.append(("move", str(x), str(y)))

    def mouseDown(self) -> None: ...

    def mouseUp(self) -> None: ...


class FakeClipboard:
    """Devuelve los textos de ``pastes`` en orden; después repite el último."""

    def __init__(self, pastes: list[str]) -> None:
        self.pastes = pastes
        self.copied: list[str] = []

    def copy(self, text: str) -> None:
        self.copied.append(text)

    def paste(self) -> str:
        return self.pastes.pop(0) if len(self.pastes) > 1 else self.pastes[0]


def gui_assistant(pastes: list[str]) -> tuple[ClaudeDesktopGuiAssistant, FakeClipboard]:
    config = AssistantGuiConfig(
        poll_s=10, reply_timeout_s=60, scroll_hotkey=["ctrl", "end"], copy_hotkey=["ctrl", "c"]
    )
    clock, clipboard = FakeClock(), FakeClipboard(pastes)
    adapter = ClaudeDesktopGuiAssistant(
        config, gui=FakeGui(), clipboard=clipboard, sleep=clock.sleep, clock=clock.now
    )
    return adapter, clipboard


def test_lee_respuesta_hasta_la_marca() -> None:
    adapter, clipboard = gui_assistant(["Moving the gym", "Moved gym to 19:00.\n<<END>>"])

    result = adapter.send("replan", expect_reply=True)

    assert result == AssistantResult(ok=True, text="Moved gym to 19:00.", sent=True, attempts=2)
    assert clipboard.copied[0] == "replan" + INSTRUCTION


def test_arrastre_no_confunde_mi_mensaje_con_la_respuesta() -> None:
    config = AssistantGuiConfig(
        poll_s=10, reply_timeout_s=60, scroll_hotkey=["ctrl", "end"],
        copy_drag_start=(0.3, 0.2), copy_drag_end=(0.9, 0.79),
    )
    mine = "replan" + INSTRUCTION  # el arrastre toma también mi mensaje
    clock, gui = FakeClock(), FakeGui()
    adapter = ClaudeDesktopGuiAssistant(
        config, gui=gui, clipboard=FakeClipboard([mine, f"{mine}\nMoved gym.\n<<END>>"]),
        sleep=clock.sleep, clock=clock.now,
    )

    result = adapter.send("replan", expect_reply=True)

    assert (result.text, result.attempts) == ("Moved gym.", 2)  # el 1.º era solo mi mensaje
    assert ("move", "576", "216") in gui.keys  # 0.3 × 1920, 0.2 × 1080


def test_timeout_devuelve_error() -> None:
    adapter, _ = gui_assistant(["still writing"])

    result = adapter.send("replan", expect_reply=True)

    assert (result.ok, result.sent, result.error) == (False, True, "timeout")
    assert result.attempts == 6  # 60 s / 10 s


class FakeAssistant:
    name = "fake"

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def send(self, prompt: str, expect_reply: bool = False) -> AssistantResult:
        self.prompts.append(prompt)
        return AssistantResult(ok=True, sent=True, text="- Moved study block to 19:00")


class FakeNotifier:
    def __init__(self) -> None:
        self.sent: list[str] = []

    def send(self, text: str, buttons: list[list[Button]] | None = None) -> None:
        self.sent.append(text)


@pytest.fixture
def kernel(tmp_path: Path) -> Kernel:
    habits = tmp_path / "habits.yaml"
    habits.write_text(HABITS, encoding="utf-8")
    prompt = tmp_path / "replan.md"
    prompt.write_text("Skipped $habit at $time: $note", encoding="utf-8")
    (tmp_path / "app.yaml").write_text(
        "modules: [tracker, agenda]\n"
        "module_config:\n"
        f"  tracker: {{ habits_file: '{habits.as_posix()}' }}\n"
        f"  agenda: {{ max_replans_per_day: 2, replan_prompt: '{prompt.as_posix()}' }}\n",
        encoding="utf-8",
    )
    kernel = Kernel.from_config(
        tmp_path,
        registry={"tracker": TrackerModule, "agenda": AgendaModule},
        data_dir=tmp_path / "data",
        clock=lambda: NOW,
        assistant=FakeAssistant(),
    )
    kernel.ctx.notifier = FakeNotifier()
    agenda = kernel.modules["agenda"]
    assert isinstance(agenda, AgendaModule)
    agenda.background = lambda job: job()  # en línea, sin hilos
    return kernel


def sent(kernel: Kernel) -> tuple[list[str], list[str]]:
    return kernel.ctx.assistant.prompts, kernel.ctx.notifier.sent


def test_habito_saltado_dispara_un_replan_y_avisa(kernel: Kernel) -> None:
    reply = kernel.dispatch(Intent("tracker", "check", "gym", False, note="stayed with friends"))

    assert reply is not None and reply.text.startswith("Saved: Gym ✗")
    prompts, messages = sent(kernel)
    assert prompts == ["Skipped Gym at 18:00: stayed with friends"]
    assert messages == ["Agenda adjusted:\n- Moved study block to 19:00"]


def test_habito_cumplido_no_dispara(kernel: Kernel) -> None:
    kernel.dispatch(Intent("tracker", "check", "gym", True))
    kernel.dispatch(Intent("tracker", "check", "reading", False))  # sin reschedule

    assert sent(kernel) == ([], [])


def test_respeta_limite_diario(kernel: Kernel) -> None:
    for _ in range(3):
        kernel.dispatch(Intent("tracker", "check", "gym", False))

    prompts, messages = sent(kernel)
    assert len(prompts) == 2 and len(messages) == 2
