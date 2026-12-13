"""Adaptadores: implementaciones concretas de los puertos. ``assistant:`` elige cuál."""

from harness.adapters.claude_desktop_gui import ClaudeDesktopGuiAssistant
from harness.adapters.outbox import OutboxOnlyAssistant
from harness.adapters.whisper_cpp import WhisperCppTranscriber
from harness.kernel.config import AppConfig
from harness.ports.assistant import Assistant
from harness.ports.transcriber import Transcriber


def build_assistant(config: AppConfig) -> Assistant:
    if config.assistant == "claude_desktop_gui":
        return ClaudeDesktopGuiAssistant(config.assistant_gui)
    return OutboxOnlyAssistant()


def build_transcriber(config: AppConfig) -> Transcriber | None:
    """``None`` si no hay ``transcriber:`` en la config: las notas de voz se rechazan."""
    if config.transcriber is None:
        return None
    return WhisperCppTranscriber(config.transcriber)


__all__ = [
    "ClaudeDesktopGuiAssistant",
    "OutboxOnlyAssistant",
    "WhisperCppTranscriber",
    "build_assistant",
    "build_transcriber",
]
