"""Lee las metas del vault de Obsidian (T11.1). Solo lee: Python no escribe el vault (ADR-0008).

Una meta es una nota en ``Projects/`` (o subcarpetas) con ``type: goal`` en el frontmatter.
El avance son las casillas bajo ``## Milestones``, hasta el siguiente encabezado de nivel 1 o 2.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

GoalStatus = Literal["active", "paused", "done"]
HEADING = re.compile(r"^(#{1,2})\s+(.*?)\s*$")
CHECKBOX = re.compile(r"^\s*[-*+]\s+\[([ xX])\]")


@dataclass(frozen=True)
class Goal:
    id: str
    title: str
    status: GoalStatus
    area: str | None
    target_date: date | None
    done: int
    total: int
    path: Path  # relativa al vault, por ejemplo Projects/The Next Launch.md

    @property
    def percent(self) -> int:
        return round(100 * self.done / self.total) if self.total else 0


@dataclass(frozen=True)
class GoalsRead:
    goals: list[Goal]
    skipped: list[Path] = field(default_factory=list)  # notas con frontmatter inválido


class _Frontmatter(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: str | None = None
    status: GoalStatus = "active"
    area: str | None = None
    target_date: date | None = None


def slug(text: str) -> str:
    """``Muévete - Human Archive`` → ``muevete-human-archive``."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def split_frontmatter(text: str) -> tuple[str | None, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return "\n".join(lines[1:i]), "\n".join(lines[i + 1 :])
    return None, text


def count_milestones(body: str) -> tuple[int, int]:
    done = total = 0
    inside = False
    for line in body.splitlines():
        heading = HEADING.match(line)
        if heading:
            inside = len(heading.group(1)) == 2 and heading.group(2).lower() == "milestones"
            continue
        box = CHECKBOX.match(line) if inside else None
        if box:
            total += 1
            done += box.group(1) != " "
    return done, total


class VaultReader:
    def __init__(self, vault_dir: Path) -> None:
        self.vault_dir = vault_dir

    def goals(self) -> GoalsRead:
        projects = self.vault_dir / "Projects"
        goals: list[Goal] = []
        skipped: list[Path] = []
        for path in sorted(projects.rglob("*.md")) if projects.is_dir() else []:
            relative = path.relative_to(self.vault_dir)
            try:
                raw, body = split_frontmatter(path.read_text(encoding="utf-8-sig"))
                data = yaml.safe_load(raw) if raw is not None else None
                if not isinstance(data, dict) or data.get("type") != "goal":
                    continue  # una nota normal, no una meta
                meta = _Frontmatter.model_validate(data)
            except (OSError, UnicodeDecodeError, yaml.YAMLError, ValidationError):
                skipped.append(relative)
                continue
            done, total = count_milestones(body)
            goals.append(
                Goal(
                    id=slug(path.stem),
                    title=path.stem,
                    status=meta.status,
                    area=meta.area,
                    target_date=meta.target_date,
                    done=done,
                    total=total,
                    path=relative,
                )
            )
        return GoalsRead(goals, skipped)
