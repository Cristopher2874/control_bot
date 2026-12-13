"""Registro de módulos disponibles. ``modules:`` en ``config/app.yaml`` elige cuáles se activan.

Para agregar un módulo: crea su carpeta aquí y regístralo en ``AVAILABLE``.
"""

from harness.kernel.module import Module

AVAILABLE: dict[str, type[Module]] = {}
