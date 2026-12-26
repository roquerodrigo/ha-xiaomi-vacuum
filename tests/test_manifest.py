import json
import tomllib
from pathlib import Path

import homeassistant
import xiaomi_vacuum_sdk

ROOT = Path(__file__).parent.parent
SDK_NAME = "xiaomi-vacuum-sdk"


def _manifest() -> dict:
    path = ROOT / "custom_components" / "xiaomi_vacuum" / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_manifest_installs_the_sdk_the_tests_run_against():
    (requirement,) = _manifest()["requirements"]
    assert requirement.startswith(f"{SDK_NAME}==")
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert requirement in pyproject["dependency-groups"]["dev"]


def test_home_assistant_does_not_use_the_sdk():
    """An exact pin of a library of Home Assistant is refused by hassfest."""
    components = Path(homeassistant.__file__).parent / "components"
    assert not [
        path
        for path in components.glob("*/manifest.json")
        if SDK_NAME in path.read_text(encoding="utf-8")
    ]


def test_the_debug_log_includes_the_sdk():
    assert _manifest()["loggers"] == [xiaomi_vacuum_sdk.__name__]
