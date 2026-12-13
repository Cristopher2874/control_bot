"""El evento: la unidad de todo lo que pasa en el día."""

from datetime import date, datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

Kind = Literal["check", "log"]
Source = Literal["telegram", "web", "cli", "system"]
Value = bool | int | float | str | None


class Event(BaseModel):
    """Algo que pasó. ``check`` = hábito sí/no; ``log`` = algo con su hora (comida, idea...)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(default_factory=lambda: uuid4().hex)
    ts: datetime
    day: date
    module: str
    kind: Kind
    key: str
    value: Value = None
    note: str | None = None
    source: Source

    @field_validator("ts")
    @classmethod
    def _con_zona_horaria(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("ts debe tener zona horaria")
        return value
