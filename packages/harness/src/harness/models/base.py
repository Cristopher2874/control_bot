from typing import Any, Protocol

from harness.config import ModelProfile
from harness.core import Message, ModelResponse

Tools = list[dict[str, Any]]
Format = str | dict[str, Any]


class ProviderError(Exception):
    """Fallo al hablar con el proveedor de modelos (conexión, HTTP, respuesta inválida)."""


class ModelProvider(Protocol):
    def chat(
        self,
        profile: ModelProfile,
        messages: list[Message],
        tools: Tools | None = None,
        format: Format | None = None,
    ) -> ModelResponse: ...
