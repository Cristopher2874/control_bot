"""Adaptadores: implementaciones concretas de los puertos. ``assistant:`` elige cuál."""

from collections.abc import Mapping

from harness.adapters.claude_desktop_gui import ClaudeDesktopGuiAssistant
from harness.adapters.ollama_interpreter import OllamaInterpreter
from harness.adapters.outbox import OutboxOnlyAssistant
from harness.adapters.rules_interpreter import RulesInterpreter
from harness.adapters.whisper_cpp import WhisperCppTranscriber
from harness.config import Settings, load_profiles
from harness.kernel.config import AppConfig
from harness.kernel.module import Module
from harness.models import OllamaProvider
from harness.ports.assistant import Assistant
from harness.ports.interpreter import Interpreter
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


def build_interpreters(
    config: AppConfig, settings: Settings, modules: Mapping[str, Module]
) -> list[Interpreter]:
    """La cadena de ``interpreter:``, en orden."""
    chain: list[Interpreter] = []
    for name in config.interpreter:
        if name == "rules":
            chain.append(RulesInterpreter(modules))
        else:
            profile = load_profiles(settings.config_dir / "models.yaml")[config.interpreter_profile]
            chain.append(OllamaInterpreter(OllamaProvider(settings), profile))
    return chain


__all__ = [
    "ClaudeDesktopGuiAssistant",
    "OllamaInterpreter",
    "OutboxOnlyAssistant",
    "RulesInterpreter",
    "WhisperCppTranscriber",
    "build_assistant",
    "build_interpreters",
    "build_transcriber",
]
