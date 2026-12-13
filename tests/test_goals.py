from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from harness.kernel import Intent, Kernel
from harness.modules.goals import GoalsModule

TZ = ZoneInfo("America/Mexico_City")
NOW = datetime(2026, 12, 12, 10, 0, tzinfo=TZ)

LAUNCH = """---
type: goal
status: active
area: Work
target_date: 2027-03-01
---

# The Next Launch

## Tasks
- [ ] not a milestone
- [x] not a milestone either

## Milestones
- [x] Landing page
- [x] Pricing
- [ ] Beta users
- [ ] Public launch
### Nested heading
- [ ] Press kit
- [ ] Retro

## Log
- [x] not a milestone
"""


@pytest.fixture
def vault(tmp_path: Path) -> Path:
    projects = tmp_path / "vault" / "Projects"
    (projects / "Sub").mkdir(parents=True)
    (projects / "The Next Launch.md").write_text(LAUNCH, encoding="utf-8")
    (projects / "Sub" / "Plain note.md").write_text("---\ntags: [x]\n---\n## Milestones\n- [x] a\n")
    (projects / "No frontmatter.md").write_text("## Milestones\n- [x] a\n", encoding="utf-8")
    (projects / "Broken.md").write_text("---\ntype: goal\nstatus: [\n---\n", encoding="utf-8")
    return tmp_path / "vault"


@pytest.fixture
def kernel(tmp_path: Path, vault: Path) -> Kernel:
    (tmp_path / "app.yaml").write_text(
        f"modules: [goals]\nvault_dir: '{vault.as_posix()}'\n", encoding="utf-8"
    )
    return Kernel.from_config(
        tmp_path, registry={"goals": GoalsModule}, data_dir=tmp_path / "data", clock=lambda: NOW
    )


def goals(kernel: Kernel) -> GoalsModule:
    module = kernel.modules["goals"]
    assert isinstance(module, GoalsModule)
    return module


def test_porcentaje_solo_bajo_milestones(kernel: Kernel, vault: Path) -> None:
    [goal] = goals(kernel).goals()

    assert (goal.id, goal.done, goal.total, goal.percent) == ("the-next-launch", 2, 6, 33)
    reply = kernel.dispatch(Intent("goals", "show"))
    assert reply is not None and "The Next Launch · 2/6 · 33%" in reply.text


def test_notas_sin_type_goal_se_ignoran(kernel: Kernel, vault: Path) -> None:
    before = {p: p.stat().st_mtime for p in vault.rglob("*.md")}

    assert [g.title for g in goals(kernel).goals()] == ["The Next Launch"]
    assert {p: p.stat().st_mtime for p in vault.rglob("*.md")} == before  # nada cambió


def test_progress_de_meta_inexistente_se_rechaza(kernel: Kernel) -> None:
    intent = kernel.interpret("progress Swimming: 2 km")
    assert intent is not None

    reply = kernel.dispatch(intent)

    assert reply is not None and reply.text.startswith("Unknown goal: Swimming")
    assert kernel.store.read_day(NOW.date()) == []


def test_close_day_incluye_avances(kernel: Kernel) -> None:
    intent = kernel.interpret("progress the next launch: sent the beta invites")
    assert intent == Intent("goals", "progress", "the-next-launch", note="sent the beta invites")
    kernel.dispatch(intent)

    digest = goals(kernel).close_day(NOW.date()).digest

    assert "Projects/The Next Launch.md" in digest
    assert "sent the beta invites" in digest
    assert "## Log" in digest
