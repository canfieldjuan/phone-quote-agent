"""The price functions (contract section 5).

Two pure functions. They are the only code that reads the menu's price maps,
and they read nothing except their arguments.
"""

from dataclasses import dataclass

from phone_quote_agent.menu import Menu
from phone_quote_agent.quote_form import Selection


class IncompleteSelectionError(ValueError):
    """A quote was asked for before vehicle class and package were both set."""


class UnknownIdError(ValueError):
    """An id that is not in the menu list it was used as."""


@dataclass(frozen=True, slots=True)
class QuoteLine:
    item_id: str
    label: str
    cents: int


@dataclass(frozen=True, slots=True)
class Quote:
    lines: tuple[QuoteLine, ...]
    total_cents: int


def item_price(item: str, vehicle_class: str, menu: Menu) -> int:
    """Price of one package or add-on for one vehicle class."""
    if vehicle_class not in menu.vehicle_class_ids():
        raise UnknownIdError(f"{vehicle_class!r} is not a vehicle class")
    if item in menu.package_ids():
        return menu.base_price_cents[(vehicle_class, item)]
    if item in menu.add_on_ids():
        return menu.add_on_price_cents[(item, vehicle_class)]
    raise UnknownIdError(f"{item!r} is not a package or an add-on")


def quote(selection: Selection, menu: Menu) -> Quote:
    """The whole quote, recomputed from the whole selection every time."""
    if selection.vehicle_class is None or selection.package is None:
        raise IncompleteSelectionError("vehicle class and package must both be set")
    if selection.package not in menu.package_ids():
        raise UnknownIdError(f"{selection.package!r} is not a package")
    unknown = selection.add_ons - menu.add_on_ids()
    if unknown:
        raise UnknownIdError(f"{sorted(unknown)} are not add-ons")

    chosen = [selection.package]
    chosen += [item.id for item in menu.add_ons if item.id in selection.add_ons]
    lines = tuple(
        QuoteLine(
            item_id=item_id,
            label=menu.label(item_id),
            cents=item_price(item_id, selection.vehicle_class, menu),
        )
        for item_id in chosen
    )
    return Quote(lines=lines, total_cents=sum(line.cents for line in lines))
