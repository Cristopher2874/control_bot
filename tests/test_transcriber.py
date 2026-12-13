import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from harness.adapters import WhisperCppTranscriber
from harness.kernel import Kernel
from harness.kernel.config import TranscriberConfig
from harness.modules.journal import JournalModule
from harness_telegram.channel import Channel

NOW = datetime(2026, 12, 12, 13, 0, tzinfo=ZoneInfo("America/Mexico_City"))
ME = 111


def test_argumentos_sin_shell(tmp_path: Path) -> None:
    exe = tmp_path / "whisper-cli.exe"
    exe.write_bytes(b"")
    (tmp_path / "ggml-small.bin").write_bytes(b"")
    config = TranscriberConfig(exe=exe, models_dir=tmp_path, ffmpeg=Path("ffmpeg.exe"))
    calls: list[tuple[Any, dict[str, Any]]] = []

    def fake_run(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append((args, kwargs))
        out = "[BLANK_AUDIO]\n meal chicken and rice\n" if len(calls) == 2 else ""
        return subprocess.CompletedProcess(args, 0, stdout=out)

    text = WhisperCppTranscriber(config, run=fake_run).transcribe(Path("voice.ogg"), "en")

    assert text == "meal chicken and rice"
    (ffmpeg, ffmpeg_kw), (whisper, whisper_kw) = calls
    for args, kwargs in calls:
        assert isinstance(args, list) and not kwargs.get("shell", False)
    assert ffmpeg[:2] == ["ffmpeg.exe", "-loglevel"] and "voice.ogg" in ffmpeg
    assert whisper[0] == str(exe)
    assert whisper[whisper.index("-m") + 1] == str(tmp_path / "ggml-small.bin")
    assert whisper[whisper.index("-l") + 1] == "en" and "-nt" in whisper
    # El WAV temporal ya no existe: no queda audio en disco.
    assert not Path(ffmpeg[-1]).exists()


class FakeTranscriber:
    name = "fake"

    def __init__(self, text: str) -> None:
        self.text = text
        self.languages: list[str] = []

    def transcribe(self, audio: Path, language: str) -> str:
        self.languages.append(language)
        return self.text


def test_texto_transcrito_sigue_el_camino_normal(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "app.yaml").write_text(
        "modules: [journal]\n"
        "transcriber: { exe: whisper-cli.exe, models_dir: models, language: en }\n",
        encoding="utf-8",
    )
    kernel = Kernel.from_config(
        config_dir, {"journal": JournalModule}, data_dir=tmp_path / "data", clock=lambda: NOW
    )
    fake = FakeTranscriber("meal chicken and rice")
    channel = Channel(kernel, ME, transcriber=fake)

    heard = channel.transcribe(ME, tmp_path / "voice.ogg", duration_s=3)
    reply = channel.handle_text(ME, heard, NOW)

    assert reply is not None and reply.text.startswith("Meal 1 logged.")
    [event] = kernel.store.read_day(NOW.date())
    assert (event.key, event.note, event.source) == ("meal", "chicken and rice", "telegram")
    assert fake.languages == ["en"]
