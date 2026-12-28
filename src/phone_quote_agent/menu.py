"""The menu and price table (contract section 3).

A menu is parsed and validated once, then never changes. Anything that is not
exactly the documented shape is rejected, so the rest of the code can treat a
`Menu` as correct by construction.
"""

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from phone_quote_agent.money_shape import is_money_shaped

ID_PATTERN = re.compile(r"[a-z][a-z0-9_]{0,31}")
BUSINESS_NAME_MAX = 60
LABEL_MAX = 40
DESCRIPTION_MAX = 200
PRICE_MIN_CENTS = 1
PRICE_MAX_CENTS = 10_000_000
PACKAGE_QUESTION_MAX = 160

_TOP_LEVEL_KEYS = frozenset(
    {
        "business_name",
        "vehicle_classes",
        "packages",
        "add_ons",
        "base_price_cents",
        "add_on_price_cents",
        "add_on_offers",
    }
)
_OPTIONAL_KEYS = frozenset({"package_question"})
_ITEM_KEYS = frozenset({"id", "label", "description"})


class MenuError(ValueError):
    """The menu file is not a valid menu. The process must not start."""


@dataclass(frozen=True, slots=True)
class Item:
    id: str
    label: str
    description: str


@dataclass(frozen=True, slots=True)
class Menu:
    # Spoken in the opening line (6.7) and given to the model (6.3).
    business_name: str
    vehicle_classes: tuple[Item, ...]
    packages: tuple[Item, ...]
    add_ons: tuple[Item, ...]
    # Keyed (vehicle_class, package) and (add_on, vehicle_class). Only the price
    # functions in pricing.py read these.
    base_price_cents: Mapping[tuple[str, str], int]
    add_on_price_cents: Mapping[tuple[str, str], int]
    # Keyed by package: the add-ons the add-on question offers with it, in the
    # order they are named (section 3, revision 33). It decides what is
    # offered and nothing else.
    add_on_offers: Mapping[str, tuple[str, ...]]
    menu_version: str
    # The business's words for the package question, or None: the question
    # then names each package by its label (section 3, revision 34).
    package_question: str | None = None

    def vehicle_class_ids(self) -> frozenset[str]:
        return frozenset(i.id for i in self.vehicle_classes)

    def package_ids(self) -> frozenset[str]:
        return frozenset(i.id for i in self.packages)

    def add_on_ids(self) -> frozenset[str]:
        return frozenset(i.id for i in self.add_ons)

    def label(self, item_id: str) -> str:
        for item in (*self.vehicle_classes, *self.packages, *self.add_ons):
            if item.id == item_id:
                return item.label
        raise KeyError(item_id)

    def description(self, add_on_id: str) -> str:
        """An add-on's description, which opens its price line (6.3)."""
        for item in self.add_ons:
            if item.id == add_on_id:
                return item.description
        raise KeyError(add_on_id)


def load_menu(path: Path) -> Menu:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise MenuError(f"cannot read menu file: {exc}") from exc
    return parse_menu(text)


def parse_menu(text: str) -> Menu:
    data = _parse_strict_json(text)
    if type(data) is not dict:
        raise MenuError("menu must be a JSON object")
    _require_exact_keys(data, _TOP_LEVEL_KEYS | (_OPTIONAL_KEYS & frozenset(data)), "menu")

    business_name = data["business_name"]
    _check_line(business_name, BUSINESS_NAME_MAX, "business_name")
    vehicle_classes = _parse_items(data["vehicle_classes"], "vehicle_classes")
    packages = _parse_items(data["packages"], "packages")
    add_ons = _parse_items(data["add_ons"], "add_ons")
    # No quote can exist without a vehicle class and a package. add_ons may be empty.
    for where, items in (("vehicle_classes", vehicle_classes), ("packages", packages)):
        if not items:
            raise MenuError(f"{where} must hold at least one item")
    # An add-on's description is spoken in front of another sentence (6.3).
    for index, item in enumerate(add_ons):
        if not item.description.endswith("."):
            raise MenuError(f"add_ons[{index}].description must end with a full stop")
    package_question: str | None = None
    if "package_question" in data:
        package_question = data["package_question"]
        _check_line(package_question, PACKAGE_QUESTION_MAX, "package_question")
        assert package_question is not None
        if not package_question.endswith("?"):
            raise MenuError("package_question must end with a question mark")

    seen: set[str] = set()
    for item in (*vehicle_classes, *packages, *add_ons):
        if item.id in seen:
            raise MenuError(f"id {item.id!r} is used more than once")
        seen.add(item.id)

    vehicle_ids = [i.id for i in vehicle_classes]
    base = _parse_price_map(
        data["base_price_cents"], vehicle_ids, [i.id for i in packages], "base_price_cents"
    )
    add_on = _parse_price_map(
        data["add_on_price_cents"], [i.id for i in add_ons], vehicle_ids, "add_on_price_cents"
    )

    offers = _parse_offers(
        data["add_on_offers"], [i.id for i in packages], frozenset(i.id for i in add_ons)
    )

    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return Menu(
        business_name=business_name,
        vehicle_classes=vehicle_classes,
        packages=packages,
        add_ons=add_ons,
        base_price_cents=MappingProxyType(base),
        add_on_price_cents=MappingProxyType(add_on),
        add_on_offers=MappingProxyType(offers),
        menu_version=hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        package_question=package_question,
    )


def _parse_strict_json(text: str) -> Any:
    def reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise MenuError(f"duplicate key {key!r}")
            result[key] = value
        return result

    try:
        # NaN and Infinity parse as floats and fail the exact-type checks below.
        return json.loads(text, object_pairs_hook=reject_duplicates)
    except MenuError:
        raise
    except (ValueError, RecursionError) as exc:
        # ValueError covers malformed JSON and an integer literal too long to
        # convert; RecursionError covers nesting too deep to parse.
        raise MenuError(f"menu is not valid JSON: {type(exc).__name__}: {exc}") from exc


def _require_exact_keys(obj: dict[str, Any], expected: frozenset[str], where: str) -> None:
    actual = frozenset(obj)
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise MenuError(f"{where}: missing keys {missing}, unexpected keys {extra}")


def _parse_items(raw: Any, where: str) -> tuple[Item, ...]:
    if type(raw) is not list:
        raise MenuError(f"{where} must be a list")
    items = []
    for index, entry in enumerate(raw):
        here = f"{where}[{index}]"
        if type(entry) is not dict:
            raise MenuError(f"{here} must be an object")
        _require_exact_keys(entry, _ITEM_KEYS, here)
        item_id, label, description = entry["id"], entry["label"], entry["description"]
        if type(item_id) is not str or ID_PATTERN.fullmatch(item_id) is None:
            raise MenuError(f"{here}: id {item_id!r} is not a valid id")
        _check_line(label, LABEL_MAX, f"{here}.label")
        _check_line(description, DESCRIPTION_MAX, f"{here}.description")
        items.append(Item(id=item_id, label=label, description=description))
    return tuple(items)


def _check_line(value: Any, max_length: int, where: str) -> None:
    if type(value) is not str:
        raise MenuError(f"{where} must be a string")
    if not 1 <= len(value) <= max_length:
        raise MenuError(f"{where} must be 1 to {max_length} characters")
    if not value.isprintable():
        raise MenuError(f"{where} must be one printable line")
    # isprintable() admits no whitespace but the plain space, so this is every edge space.
    if value[0] == " " or value[-1] == " ":
        raise MenuError(f"{where} must not start or end with a space")
    if is_money_shaped(value):
        raise MenuError(f"{where} must not state money")


def _parse_price_map(
    raw: Any, outer_ids: list[str], inner_ids: list[str], where: str
) -> dict[tuple[str, str], int]:
    if type(raw) is not dict:
        raise MenuError(f"{where} must be an object")
    _require_exact_keys(raw, frozenset(outer_ids), where)
    prices: dict[tuple[str, str], int] = {}
    for outer in outer_ids:
        row = raw[outer]
        if type(row) is not dict:
            raise MenuError(f"{where}.{outer} must be an object")
        _require_exact_keys(row, frozenset(inner_ids), f"{where}.{outer}")
        for inner in inner_ids:
            cents = row[inner]
            # `type(...) is int` on purpose: True is an int subclass and 150.0 is a float.
            if type(cents) is not int or not PRICE_MIN_CENTS <= cents <= PRICE_MAX_CENTS:
                raise MenuError(
                    f"{where}.{outer}.{inner} must be an integer from "
                    f"{PRICE_MIN_CENTS} to {PRICE_MAX_CENTS}"
                )
            prices[(outer, inner)] = cents
    return prices


def _parse_offers(
    raw: Any, package_ids: list[str], add_on_ids: frozenset[str]
) -> dict[str, tuple[str, ...]]:
    """`add_on_offers` (section 3): exactly one key for each package, each
    value a list of this menu's add-on ids with no id twice. A list may be
    empty."""
    where = "add_on_offers"
    if type(raw) is not dict:
        raise MenuError(f"{where} must be an object")
    _require_exact_keys(raw, frozenset(package_ids), where)
    offers: dict[str, tuple[str, ...]] = {}
    for package in package_ids:
        listed = raw[package]
        if type(listed) is not list:
            raise MenuError(f"{where}.{package} must be a list")
        for item_id in listed:
            # `type(...) is str` first: an unhashable value must not reach the set.
            if type(item_id) is not str or item_id not in add_on_ids:
                raise MenuError(f"{where}.{package} must hold add-on ids of this menu")
        if len(set(listed)) != len(listed):
            raise MenuError(f"{where}.{package} names an add-on more than once")
        offers[package] = tuple(listed)
    return offers
