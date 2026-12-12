import json
from pathlib import Path

import httpx
import pytest
from harness.config import Settings, load_profiles
from harness.core import Message
from harness.models import OllamaProvider

MODELS_YAML = Path(__file__).parents[1] / "config" / "models.yaml"


def test_payload_y_parseo() -> None:
    recibido: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        recibido["url"] = str(request.url)
        recibido["json"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "model": "gemma4:e4b",
                "message": {"role": "assistant", "content": "hola"},
                "prompt_eval_count": 12,
                "eval_count": 3,
            },
        )

    settings = Settings(ollama_url="http://ollama.test", _env_file=None)
    provider = OllamaProvider(settings, client=httpx.Client(transport=httpx.MockTransport(handler)))
    profile = load_profiles(MODELS_YAML)["standard"]

    response = provider.chat(profile, [Message("user", "hola")])

    assert recibido["url"] == "http://ollama.test/api/chat"
    assert recibido["json"]["model"] == profile.model
    assert recibido["json"]["options"]["num_ctx"] == profile.num_ctx
    assert recibido["json"]["stream"] is False
    assert response.message.content == "hola"
    assert (response.prompt_tokens, response.completion_tokens) == (12, 3)
    assert response.latency_ms >= 0


@pytest.mark.ollama
def test_hola_real() -> None:
    settings = Settings()
    profiles = load_profiles(MODELS_YAML)
    profile = profiles.default_profile
    provider = OllamaProvider(settings)
    try:
        response = provider.chat(profile, [Message("user", "Responde solo: hola")])
    finally:
        provider.close()

    assert profile.locality == "local"
    assert response.message.content.strip()
    assert response.completion_tokens > 0
