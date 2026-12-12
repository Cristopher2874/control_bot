from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

Locality = Literal["local", "cloud"]


class ModelProfile(BaseModel):
    """Un perfil de modelo. ``locality`` es obligatorio y nunca se deduce de la URL."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    model: str
    locality: Locality
    num_ctx: int | None = None
    temperature: float | None = None
    supports_tools: bool = False


class Profiles(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    default: str
    profiles: dict[str, ModelProfile]

    @model_validator(mode="before")
    @classmethod
    def _nombre_desde_clave(cls, data: Any) -> Any:
        # En el YAML el nombre es la clave; se copia al perfil para no repetirlo.
        if isinstance(data, dict) and isinstance(data.get("profiles"), dict):
            data = dict(data)
            data["profiles"] = {
                key: {"name": key, **value} if isinstance(value, dict) else value
                for key, value in data["profiles"].items()
            }
        return data

    @model_validator(mode="after")
    def _default_existe(self) -> "Profiles":
        if self.default not in self.profiles:
            disponibles = ", ".join(sorted(self.profiles)) or "(ninguno)"
            raise ValueError(
                f"default apunta a '{self.default}', que no existe. Perfiles: {disponibles}"
            )
        return self

    def __getitem__(self, name: str) -> ModelProfile:
        try:
            return self.profiles[name]
        except KeyError:
            disponibles = ", ".join(sorted(self.profiles))
            raise KeyError(f"Perfil '{name}' no existe. Perfiles: {disponibles}") from None

    @property
    def default_profile(self) -> ModelProfile:
        return self.profiles[self.default]


def load_profiles(path: Path) -> Profiles:
    """Lee y valida ``models.yaml``. Lanza ``pydantic.ValidationError`` si es inválido."""
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return Profiles.model_validate(data)
