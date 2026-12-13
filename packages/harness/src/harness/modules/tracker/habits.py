"""Hábitos genéricos de sí o no, definidos en ``config/habits.yaml``.

Dos tipos:
- ``ask``: se responde (tiene ``question``).
- ``auto``: se calcula contando eventos ``log`` (por ejemplo, 3 comidas).
"""

from datetime import time
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator


class AutoRule(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    count_log: str
    at_least: int = Field(ge=1)


class Habit(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    label: str
    question: str | None = None
    ask: Literal["on_wake"] | None = None
    ask_at: time | None = None
    reschedule: bool = False
    auto: AutoRule | None = None

    @model_validator(mode="after")
    def _ask_o_auto(self) -> "Habit":
        if (self.question is None) == (self.auto is None):
            raise ValueError(f"'{self.key}': define exactamente uno de 'question' o 'auto'")
        if self.auto is not None and (self.ask or self.ask_at or self.reschedule):
            raise ValueError(f"'{self.key}': un hábito auto no lleva ask, ask_at ni reschedule")
        return self

    @property
    def is_auto(self) -> bool:
        return self.auto is not None


class HabitsFile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    habits: list[Habit]

    @model_validator(mode="after")
    def _claves_unicas(self) -> "HabitsFile":
        keys = [h.key for h in self.habits]
        repetidas = {k for k in keys if keys.count(k) > 1}
        if repetidas:
            raise ValueError(f"Hábitos repetidos: {', '.join(sorted(repetidas))}")
        return self


def load_habits(path: Path) -> list[Habit]:
    """Lee y valida ``habits.yaml``. Lanza ``pydantic.ValidationError`` si es inválido."""
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return HabitsFile.model_validate(data).habits
