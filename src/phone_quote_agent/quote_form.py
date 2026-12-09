"""The quote form: one call's selection and its version (contract section 4)."""

from dataclasses import dataclass, field, replace
from enum import Enum

from phone_quote_agent.menu import Menu


@dataclass(frozen=True, slots=True)
class Selection:
    vehicle_class: str | None = None
    package: str | None = None
    add_ons: frozenset[str] = field(default_factory=frozenset)

    @property
    def is_complete(self) -> bool:
        return self.vehicle_class is not None and self.package is not None


class Outcome(Enum):
    CHANGED = "changed"  # selection changed, version went up by one
    NO_OP = "no_op"  # valid id, selection already had that value
    REJECTED = "rejected"  # id is not in the menu list for this operation


class QuoteForm:
    """Holds only menu ids. Every operation is checked against the menu first."""

    def __init__(self, menu: Menu) -> None:
        self._menu = menu
        self._selection = Selection()
        self._version = 0

    @property
    def selection(self) -> Selection:
        return self._selection

    @property
    def version(self) -> int:
        return self._version

    def set_vehicle_class(self, item_id: str) -> Outcome:
        if item_id not in self._menu.vehicle_class_ids():
            return Outcome.REJECTED
        return self._apply(replace(self._selection, vehicle_class=item_id))

    def set_package(self, item_id: str) -> Outcome:
        if item_id not in self._menu.package_ids():
            return Outcome.REJECTED
        return self._apply(replace(self._selection, package=item_id))

    def add_add_on(self, item_id: str) -> Outcome:
        if item_id not in self._menu.add_on_ids():
            return Outcome.REJECTED
        return self._apply(replace(self._selection, add_ons=self._selection.add_ons | {item_id}))

    def remove_add_on(self, item_id: str) -> Outcome:
        if item_id not in self._menu.add_on_ids():
            return Outcome.REJECTED
        return self._apply(replace(self._selection, add_ons=self._selection.add_ons - {item_id}))

    def _apply(self, new: Selection) -> Outcome:
        if new == self._selection:
            return Outcome.NO_OP
        self._selection = new
        self._version += 1
        return Outcome.CHANGED
