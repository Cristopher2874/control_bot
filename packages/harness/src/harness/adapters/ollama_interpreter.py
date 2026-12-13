"""Intérprete con un modelo local de Ollama (T10.2).

El modelo responde JSON con un schema armado desde los ``IntentSpec``. Aun así su salida no
es de fiar: se valida con Pydantic y contra los specs antes de convertirla en ``Intent``.
"""

from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict, StrictBool, StrictInt, ValidationError

from harness.config import ModelProfile
from harness.core import Message
from harness.kernel.module import Intent, IntentSpec
from harness.models import ModelProvider, ProviderError
from harness.ports.interpreter import InterpretError

NONE = "none"


class _Output(BaseModel):
    model_config = ConfigDict(extra="forbid")

    module: str
    action: str | None = None
    key: str | None = None
    value: StrictBool | StrictInt | None = None
    note: str | None = None


def output_schema(specs: list[IntentSpec]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "module": {"type": "string", "enum": [*sorted({s.module for s in specs}), NONE]},
            "action": {"type": "string", "enum": sorted({s.action for s in specs})},
            "key": {"type": "string", "enum": sorted({k for s in specs for k in s.keys})},
            "value": {"type": ["boolean", "integer", "null"]},
            "note": {"type": ["string", "null"]},
        },
        "required": ["module"],
    }


def system_prompt(specs: list[IntentSpec], today: date) -> str:
    kinds = {"bool": "true or false", "int1_5": "an integer from 1 to 5", "none": "null"}
    lines = [
        "You turn one short message from the user into a JSON record for their personal log.",
        f"Today is {today:%A}, {today.isoformat()}.",
        "",
        "Possible records:",
    ]
    for s in specs:
        lines.append(
            f'- module "{s.module}", action "{s.action}", key one of {list(s.keys)}, '
            f"value: {kinds[s.value]}. {s.description}"
        )
    lines += [
        "",
        "Rules:",
        "- Only what the user said; never invent values.",
        "- Remarks, observations or anything that fits no record clearly: answer none. "
        "They are kept as a plain note anyway, so none loses nothing.",
        '- "note" holds the extra details, in the user\'s own words. Use null if there are none.',
        f'- If no record applies, answer {{"module": "{NONE}"}}.',
    ]
    return "\n".join(lines)


def to_intent(raw: str, specs: list[IntentSpec]) -> Intent | None:
    """Valida la respuesta del modelo. ``InterpretError`` si no cumple los specs."""
    try:
        out = _Output.model_validate_json(raw)
    except ValidationError:
        raise InterpretError("output does not match the schema") from None
    if out.module == NONE:
        return None
    spec = next(
        (
            s for s in specs
            if (s.module, s.action) == (out.module, out.action) and out.key in s.keys
        ),
        None,
    )
    if spec is None:
        raise InterpretError("unknown module, action or key")
    valid = {
        "bool": isinstance(out.value, bool),
        "int1_5": type(out.value) is int and 1 <= out.value <= 5,
        "none": out.value is None,
    }
    if not valid[spec.value]:
        raise InterpretError("wrong value type")
    note = (out.note or "").strip() or None
    if spec.needs_note and note is None:
        raise InterpretError("missing note")
    return Intent(spec.module, spec.action, key=out.key, value=out.value, note=note)


class OllamaInterpreter:
    name = "ollama"

    def __init__(self, provider: ModelProvider, profile: ModelProfile) -> None:
        if profile.locality != "local":
            raise ValueError(f"El intérprete exige un perfil local, no '{profile.name}'")
        self._provider = provider
        self._profile = profile.model_copy(update={"temperature": 0.0})

    def interpret(self, text: str, specs: list[IntentSpec], today: date) -> Intent | None:
        if not specs:
            return None
        messages = [Message("system", system_prompt(specs, today)), Message("user", text)]
        try:
            response = self._provider.chat(self._profile, messages, format=output_schema(specs))
        except ProviderError as error:
            raise InterpretError("ollama unavailable") from error
        return to_intent(response.message.content, specs)
