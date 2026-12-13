"""Registro de módulos disponibles. ``modules:`` en ``config/app.yaml`` elige cuáles se activan.

Para agregar un módulo: crea su carpeta aquí y regístralo en ``AVAILABLE``.
"""

from harness.kernel.module import Module
from harness.modules.agenda import AgendaModule
from harness.modules.finances import FinancesModule
from harness.modules.goals import GoalsModule
from harness.modules.journal import JournalModule
from harness.modules.tracker import TrackerModule

AVAILABLE: dict[str, type[Module]] = {
    TrackerModule.name: TrackerModule,
    JournalModule.name: JournalModule,
    GoalsModule.name: GoalsModule,
    AgendaModule.name: AgendaModule,
    FinancesModule.name: FinancesModule,
}
