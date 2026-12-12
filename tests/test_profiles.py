from pathlib import Path

import pytest
from harness.config import load_profiles
from pydantic import ValidationError

MODELS_YAML = Path(__file__).parents[1] / "config" / "models.yaml"


def test_load_profiles_valido() -> None:
    profiles = load_profiles(MODELS_YAML)

    assert profiles.default_profile.locality == "local"
    assert profiles["standard"].name == "standard"


def test_perfil_sin_locality_falla(tmp_path: Path) -> None:
    path = tmp_path / "models.yaml"
    path.write_text("default: a\nprofiles:\n  a: { model: gemma4:e2b }\n", encoding="utf-8")

    with pytest.raises(ValidationError, match="locality"):
        load_profiles(path)
