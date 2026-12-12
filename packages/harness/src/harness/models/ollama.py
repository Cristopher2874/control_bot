import time
from typing import Any

import httpx

from harness.config import ModelProfile, Settings
from harness.core import Message, ModelResponse
from harness.models.base import Format, ProviderError, Tools


class OllamaProvider:
    """Habla con ``POST /api/chat`` de Ollama sin streaming, vía httpx directo."""

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self._url = settings.ollama_url.rstrip("/")
        self._client = client or httpx.Client(timeout=settings.request_timeout_s)

    def close(self) -> None:
        self._client.close()

    def chat(
        self,
        profile: ModelProfile,
        messages: list[Message],
        tools: Tools | None = None,
        format: Format | None = None,
    ) -> ModelResponse:
        payload = self._payload(profile, messages, tools, format)
        start = time.perf_counter()
        try:
            response = self._client.post(f"{self._url}/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()
        except httpx.ConnectError as e:
            raise ProviderError(
                f"No se pudo conectar a Ollama en {self._url}. ¿Está corriendo Ollama?"
            ) from e
        except httpx.TimeoutException as e:
            raise ProviderError(
                f"Ollama no respondió a tiempo ({profile.model}). "
                "Sube HARNESS_REQUEST_TIMEOUT_S o usa un perfil más ligero."
            ) from e
        except httpx.HTTPStatusError as e:
            raise ProviderError(
                f"Ollama devolvió {e.response.status_code} para '{profile.model}': "
                f"{_error_de_ollama(e.response)}"
            ) from e
        except ValueError as e:
            raise ProviderError("Ollama devolvió una respuesta que no es JSON.") from e
        latency_ms = (time.perf_counter() - start) * 1000
        return _parse(data, profile, latency_ms)

    @staticmethod
    def _payload(
        profile: ModelProfile,
        messages: list[Message],
        tools: Tools | None,
        format: Format | None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": profile.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
        }
        options: dict[str, Any] = {}
        if profile.num_ctx is not None:
            options["num_ctx"] = profile.num_ctx
        if profile.temperature is not None:
            options["temperature"] = profile.temperature
        if options:
            payload["options"] = options
        # tools y format se pasan tal cual; interpretarlos es trabajo de T2.1.
        if tools is not None:
            payload["tools"] = tools
        if format is not None:
            payload["format"] = format
        return payload


def _parse(data: Any, profile: ModelProfile, latency_ms: float) -> ModelResponse:
    try:
        msg = data["message"]
        message = Message(role=msg.get("role", "assistant"), content=msg.get("content", ""))
    except (KeyError, TypeError, AttributeError) as e:
        raise ProviderError("La respuesta de Ollama no trae 'message'.") from e
    return ModelResponse(
        message=message,
        model=data.get("model", profile.model),
        prompt_tokens=int(data.get("prompt_eval_count", 0)),
        completion_tokens=int(data.get("eval_count", 0)),
        latency_ms=latency_ms,
    )


def _error_de_ollama(response: httpx.Response) -> str:
    try:
        return str(response.json().get("error", ""))[:200]
    except ValueError:
        return response.text[:200]
