from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Ajustes de ejecución. Vienen del entorno (prefijo ``HARNESS_``) o de ``.env``.

    Se leen al instanciar, nunca al importar.
    """

    model_config = SettingsConfigDict(
        env_prefix="HARNESS_",
        env_file=".env",
        extra="ignore",
    )

    ollama_url: str = "http://localhost:11434"
    request_timeout_s: float = 120.0
    config_dir: Path = Path("config")
    # Telegram (T7.1): solo este chat puede usar el bot.
    telegram_token: SecretStr | None = None
    telegram_chat_id: int | None = None
