"""Tipos base del harness: dataclasses puras, sin I/O ni dependencias externas."""

from dataclasses import dataclass
from typing import Any, Literal

Role = Literal["system", "user", "assistant", "tool"]


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class Message:
    role: Role
    content: str
    tool_calls: tuple[ToolCall, ...] | None = None


@dataclass(frozen=True)
class ModelResponse:
    message: Message
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float


__all__ = ["Message", "ModelResponse", "Role", "ToolCall"]
