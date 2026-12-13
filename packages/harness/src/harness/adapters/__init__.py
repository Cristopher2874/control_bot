"""Adaptadores: implementaciones concretas de los puertos. ``assistant:`` elige cuál."""

from harness.adapters.claude_desktop_gui import ClaudeDesktopGuiAssistant
from harness.adapters.outbox import OutboxOnlyAssistant
from harness.kernel.config import AppConfig
from harness.ports.assistant import Assistant


def build_assistant(config: AppConfig) -> Assistant:
    if config.assistant == "claude_desktop_gui":
        return ClaudeDesktopGuiAssistant(config.assistant_gui)
    return OutboxOnlyAssistant()


__all__ = ["ClaudeDesktopGuiAssistant", "OutboxOnlyAssistant", "build_assistant"]
