from dataclasses import dataclass

from harness.config import ModelProfile
from harness.core import Message, ModelResponse
from harness.models.base import Format, Tools


@dataclass(frozen=True)
class FakeCall:
    profile: ModelProfile
    messages: list[Message]
    tools: Tools | None
    format: Format | None


class FakeProvider:
    """Proveedor para tests: devuelve respuestas predefinidas en orden y guarda las llamadas.

    Una respuesta puede ser un ``ModelResponse`` completo o solo el texto del asistente.
    """

    def __init__(self, responses: list[ModelResponse | str]) -> None:
        self._responses = list(responses)
        self.calls: list[FakeCall] = []

    def chat(
        self,
        profile: ModelProfile,
        messages: list[Message],
        tools: Tools | None = None,
        format: Format | None = None,
    ) -> ModelResponse:
        self.calls.append(FakeCall(profile, list(messages), tools, format))
        if not self._responses:
            raise AssertionError("FakeProvider se quedó sin respuestas predefinidas.")
        response = self._responses.pop(0)
        if isinstance(response, str):
            return ModelResponse(
                message=Message("assistant", response),
                model=profile.model,
                prompt_tokens=0,
                completion_tokens=0,
                latency_ms=0.0,
            )
        return response
