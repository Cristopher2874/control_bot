"""Configuración del centro de mando: ``config/app.yaml``."""

from datetime import time
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from pydantic import BaseModel, ConfigDict, field_validator


class AssistantGuiConfig(BaseModel):
    """Tiempos y atajos para manejar Claude Desktop por GUI. Ajústalos a tu PC."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    search_hotkey: list[str] = ["win", "s"]
    app_name: str = "Claude"
    search_wait_s: float = 1.5
    startup_wait_s: float = 10.0
    new_chat_hotkey: list[str] = ["ctrl", "n"]
    new_chat_wait_s: float = 2.0
    paste_wait_s: float = 1.0


WHISPER_MODELS = {
    "base": "ggml-base.bin",  # el más rápido, el menos preciso
    "small": "ggml-small.bin",  # equilibrio (~11 s por 30 s de audio en esta PC)
    "turbo": "ggml-large-v3-turbo-q5_0.bin",  # el más preciso, el más lento
}


class TranscriberConfig(BaseModel):
    """Notas de voz (T10.1). El ejecutable y el modelo salen de aquí, nunca del mensaje."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    use: Literal["whisper_cpp"] = "whisper_cpp"
    exe: Path
    models_dir: Path
    model: Literal["base", "small", "turbo"] = "small"
    language: str = "en"
    threads: int = 8
    ffmpeg: Path | None = None  # si no se da, se busca en el PATH

    @property
    def model_path(self) -> Path:
        return self.models_dir / WHISPER_MODELS[self.model]


LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


class WebConfig(BaseModel):
    """La página local (T9.1). Solo escucha en la propia PC hasta la fase 13."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    host: str = "127.0.0.1"
    port: int = 8765

    @field_validator("host")
    @classmethod
    def _solo_local(cls, value: str) -> str:
        if value not in LOOPBACK_HOSTS:
            raise ValueError(f"web.host debe ser local ({', '.join(sorted(LOOPBACK_HOSTS))})")
        return value


class AppConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    timezone: str = "America/Mexico_City"
    day_starts_at: time = time(4, 0)
    data_dir: Path = Path(".harness")
    modules: list[str] = []
    module_config: dict[str, dict[str, Any]] = {}
    assistant: Literal["outbox_only", "claude_desktop_gui"] = "outbox_only"
    vault_dir: Path | None = None  # solo lectura: para avisar cuando la daily ya se escribió
    close_alert_at: time = time(23, 0)
    snooze_minutes: int = 60
    morning_at: time = time(9, 0)
    weekly_review_at: time = time(20, 0)
    check_every_minutes: int = 5  # cada cuánto el scheduler revisa si toca un recordatorio
    assistant_gui: AssistantGuiConfig = AssistantGuiConfig()
    web: WebConfig = WebConfig()
    transcriber: TranscriberConfig | None = None  # sin esto, las notas de voz se rechazan

    @field_validator("timezone")
    @classmethod
    def _zona_valida(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as e:
            raise ValueError(f"Zona horaria desconocida: {value}") from e
        return value

    @field_validator("modules")
    @classmethod
    def _sin_repetidos(cls, value: list[str]) -> list[str]:
        repetidos = {m for m in value if value.count(m) > 1}
        if repetidos:
            raise ValueError(f"Módulos repetidos en modules: {', '.join(sorted(repetidos))}")
        return value

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


def load_app_config(path: Path) -> AppConfig:
    """Lee y valida ``app.yaml``. Lanza ``pydantic.ValidationError`` si es inválido."""
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return AppConfig.model_validate(data)
