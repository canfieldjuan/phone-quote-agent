import copy
import json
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
