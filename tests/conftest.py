import copy
import json
import os
from pathlib import Path

import pytest

from phone_quote_agent.menu import Menu, load_menu

MENU_PATH = Path(__file__).resolve().parent.parent / "config" / "menu.json"


@pytest.fixture(scope="session")
def menu() -> Menu:
    return load_menu(MENU_PATH)


@pytest.fixture(scope="session")
def _raw_menu() -> dict:
    return json.loads(MENU_PATH.read_text(encoding="utf-8"))


@pytest.fixture
def raw_menu(_raw_menu) -> dict:
    """The sample menu as plain data, free to mutate in one test."""
    return copy.deepcopy(_raw_menu)


# The model client library's own environment variables (contract section 11).
# The suite clears them, so a developer's shell cannot change what a test
# sees; the tests of evidence 16 set each one themselves.
LIBRARY_VARIABLES = (
    "ANTHROPIC_BASE_URL",
    "ANTHROPIC_CUSTOM_HEADERS",
    "ANTHROPIC_LOG",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_PROFILE",
    "ANTHROPIC_CONFIG_DIR",
)


@pytest.fixture(autouse=True)
def _no_library_environment(monkeypatch):
    for name in LIBRARY_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    for name in [n for n in os.environ if n.startswith("ANTHROPIC_OPEN_TELEMETRY")]:
        monkeypatch.delenv(name)
