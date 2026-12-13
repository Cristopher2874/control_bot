"""Intérprete de reglas: el ``parse`` de cada módulo, en el orden de ``modules:``."""

from collections.abc import Mapping
from datetime import date

from harness.kernel.module import Intent, IntentSpec, Module


class RulesInterpreter:
    name = "rules"

    def __init__(self, modules: Mapping[str, Module]) -> None:
        self._modules = modules

    def interpret(self, text: str, specs: list[IntentSpec], today: date) -> Intent | None:
        for module in self._modules.values():
            intent = module.parse(text)
            if intent is not None:
                return intent
        return None
