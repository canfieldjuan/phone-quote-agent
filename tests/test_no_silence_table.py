"""Contract section 12 item 32 (f): the table of state by response, walked.
For each state and each response at least one line is sent, and the state
after is the one the table names. Where a hold ends or the add-on price
question is emptied, the last question sent is named too: in `READ_BACK` it
is the read-back's or the confirm question, and only then is a `confirm` in
the next response accepted. The real call session with the production menu
and fixed lines."""

import pytest
from test_end_of_quote import Call, K

from phone_quote_agent.session import (
    AddAddOn,
    Confirm,
    DeclineOffMenu,
    RequestHandoff,
    SayPrice,
    SetPackage,
    SetVehicleClass,
    State,
)

ASKS = "It removes bonded dirt. Would you like that added?"
EXPLAINS = "It removes bonded dirt."


def _vehicle_only():
    """An SUV, and the headlight restoration's price heard: the one add-on
    that is priced and not in the quote in every later state."""
    call = Call()
    call.turn([SetVehicleClass("suv")])
    call.turn([SayPrice("headlight_restoration")])
    return call


def _price_line_asked():
    call = _vehicle_only()
    call.turn([SetPackage("exterior")])
    return call


def _add_on_question_asked():
    call = _price_line_asked()
    call.turn([])
    return call


def _read_back():
    call = _add_on_question_asked()
    call.turn([])
    assert call.session.state is State.READ_BACK
    return call


def _confirmed():
    call = _read_back()
    call.turn([Confirm(call.session.version)])
    assert call.session.state is State.CONFIRMED
    return call


def _held(state):
    def build():
        call = state()
        call.turn([], ASKS)
        assert call.session.held
        return call

    return build


def _line_unanswered(state):
    def build():
        call = state()
        call.turn([SayPrice("clay_wax")])
        assert call.session.add_on_price_question == ("clay_wax",)
        return call

    return build


STATES = {
    "nothing selected": Call,
    "vehicle only": _vehicle_only,
    "price line asked": _price_line_asked,
    "add-on question asked": _add_on_question_asked,
    "held, COLLECTING": _held(_add_on_question_asked),
    "held, READ_BACK": _held(_read_back),
    "held, CONFIRMED": _held(_confirmed),
    "line unanswered, COLLECTING": _line_unanswered(_add_on_question_asked),
    "line unanswered, CONFIRMED": _line_unanswered(_confirmed),
    "READ_BACK": _read_back,
    "CONFIRMED": _confirmed,
}

RESPONSES = {
    "reply that asks": lambda v: ([], ASKS),
    "reply that does not": lambda v: ([], EXPLAINS),
    "nothing": lambda v: ([], None),
    "confirm": lambda v: ([Confirm(v)], None),
    "add, not priced": lambda v: ([AddAddOn("engine_bay")], None),
    "add, priced": lambda v: ([AddAddOn("headlight_restoration")], None),
    "say_price of an add-on": lambda v: ([SayPrice("engine_bay")], None),
    "caller_asked": lambda v: ([RequestHandoff("caller_asked")], None),
    "off-menu alone": lambda v: ([DeclineOffMenu()], None),
    "vehicle change": lambda v: ([SetVehicleClass("truck")], None),
    "package change": lambda v: ([SetPackage("full")], None),
}

QUESTIONS = (
    K.ASK_VEHICLE,
    K.ASK_PACKAGE,
    K.PRICE_LINE,
    K.ASK_ADD_ONS,
    K.ADD_ON_PRICE_LINE,
    K.READ_BACK,
    K.CONFIRM_QUESTION,
    # "Would you like to change anything, or are you all set?"
    K.CONFIRMATION,
)


def walk(state, response):
    """One cell: the lines sent, the state after, whether a hold ended or the
    question was emptied, the last question sent, and whether a `confirm` in
    the next response is accepted."""
    call = STATES[state]()
    session = call.session
    was_open = session.held or bool(session.add_on_price_question)
    proposals, reply = RESPONSES[response](session.version)
    says = call.turn(proposals, reply)
    lines = tuple(
        "asks" if s.text == ASKS else "reply" if s.kind is K.MODEL_REPLY else s.kind.value
        for s in says
    )
    settled = was_open and not session.held and not session.add_on_price_question
    asked = [s for s in call.sent if s.kind in QUESTIONS or s.text == ASKS]
    last = "asks" if asked[-1].text == ASKS else asked[-1].kind.value
    after = session.state
    confirms = None
    if settled:
        before = dict(session.snapshots)
        call.turn([Confirm(session.version)])
        confirms = session.snapshots != before
    return lines, after.value, settled, last, confirms


# Each cell: the lines sent, in order, and the state after. Read against 6.2
# rule 2 and 6.3 cell by cell; the session did not write it.
TABLE = {
    "nothing selected": {
        "reply that asks": ("asks", "collecting"),
        "reply that does not": ("reply + ask_vehicle", "collecting"),
        "nothing": ("ask_vehicle", "collecting"),
        "confirm": ("ask_vehicle", "collecting"),
        "add, not priced": ("change_acknowledged + ask_vehicle", "collecting"),
        "add, priced": ("change_acknowledged + ask_vehicle", "collecting"),
        "say_price of an add-on": ("ask_vehicle", "collecting"),
        "caller_asked": ("no_one_available + ask_vehicle", "collecting"),
        "off-menu alone": ("off_menu + ask_vehicle", "collecting"),
        "vehicle change": ("change_acknowledged + ask_package", "collecting"),
        "package change": ("change_acknowledged + ask_vehicle", "collecting"),
    },
    "vehicle only": {
        "reply that asks": ("asks", "collecting"),
        "reply that does not": ("reply + ask_package", "collecting"),
        "nothing": ("ask_package", "collecting"),
        "confirm": ("ask_package", "collecting"),
        "add, not priced": ("change_acknowledged + ask_package", "collecting"),
        "add, priced": ("change_acknowledged + ask_package", "collecting"),
        "say_price of an add-on": ("price + ask_package", "collecting"),
        "caller_asked": ("no_one_available + ask_package", "collecting"),
        "off-menu alone": ("off_menu + ask_package", "collecting"),
        "vehicle change": ("change_acknowledged + ask_package", "collecting"),
        "package change": ("price_line", "collecting"),
    },
    "price line asked": {
        "reply that asks": ("asks", "collecting"),
        "reply that does not": ("reply + ask_add_ons", "collecting"),
        "nothing": ("ask_add_ons", "collecting"),
        "confirm": ("ask_add_ons", "collecting"),
        "add, not priced": ("add_on_price_line", "collecting"),
        "add, priced": ("read_back", "read_back"),
        "say_price of an add-on": ("add_on_price_line", "collecting"),
        "caller_asked": ("no_one_available + ask_add_ons", "collecting"),
        "off-menu alone": ("off_menu + ask_add_ons", "collecting"),
        "vehicle change": ("price_line", "collecting"),
        "package change": ("price_line", "collecting"),
    },
    "add-on question asked": {
        "reply that asks": ("asks", "collecting"),
        "reply that does not": ("reply + read_back", "read_back"),
        "nothing": ("read_back", "read_back"),
        "confirm": ("read_back", "read_back"),
        "add, not priced": ("add_on_price_line", "collecting"),
        "add, priced": ("read_back", "read_back"),
        "say_price of an add-on": ("add_on_price_line", "collecting"),
        "caller_asked": ("no_one_available + read_back", "read_back"),
        "off-menu alone": ("off_menu + read_back", "read_back"),
        "vehicle change": ("read_back", "read_back"),
        "package change": ("read_back", "read_back"),
    },
    "held, COLLECTING": {
        "reply that asks": ("asks", "collecting"),
        "reply that does not": ("reply + read_back", "read_back"),
        "nothing": ("read_back", "read_back"),
        "confirm": ("read_back", "read_back"),
        "add, not priced": ("add_on_price_line", "collecting"),
        "add, priced": ("read_back", "read_back"),
        "say_price of an add-on": ("add_on_price_line", "collecting"),
        "caller_asked": ("no_one_available + read_back", "read_back"),
        "off-menu alone": ("off_menu + read_back", "read_back"),
        "vehicle change": ("read_back", "read_back"),
        "package change": ("read_back", "read_back"),
    },
    "held, READ_BACK": {
        "reply that asks": ("asks", "read_back"),
        "reply that does not": ("reply + confirm_question", "read_back"),
        "nothing": ("confirm_question", "read_back"),
        "confirm": ("confirm_question", "read_back"),
        "add, not priced": ("add_on_price_line", "collecting"),
        "add, priced": ("read_back", "read_back"),
        "say_price of an add-on": ("add_on_price_line", "collecting"),
        "caller_asked": ("no_one_available + confirm_question", "read_back"),
        "off-menu alone": ("off_menu + confirm_question", "read_back"),
        "vehicle change": ("read_back", "read_back"),
        "package change": ("read_back", "read_back"),
    },
    "held, CONFIRMED": {
        "reply that asks": ("asks", "confirmed"),
        "reply that does not": ("reply", "confirmed"),
        "nothing": ("confirmation", "confirmed"),
        "confirm": ("confirmation", "confirmed"),
        "add, not priced": ("add_on_price_line", "confirmed"),
        "add, priced": ("read_back", "read_back"),
        "say_price of an add-on": ("add_on_price_line", "confirmed"),
        "caller_asked": ("no_one_available", "confirmed"),
        "off-menu alone": ("off_menu", "confirmed"),
        "vehicle change": ("read_back", "read_back"),
        "package change": ("read_back", "read_back"),
    },
    "line unanswered, COLLECTING": {
        "reply that asks": ("asks", "collecting"),
        "reply that does not": ("reply + read_back", "read_back"),
        "nothing": ("read_back", "read_back"),
        "confirm": ("add_on_price_line", "collecting"),
        "add, not priced": ("add_on_price_line", "collecting"),
        "add, priced": ("read_back", "read_back"),
        "say_price of an add-on": ("add_on_price_line", "collecting"),
        "caller_asked": ("no_one_available + read_back", "read_back"),
        "off-menu alone": ("off_menu + read_back", "read_back"),
        "vehicle change": ("read_back", "read_back"),
        "package change": ("read_back", "read_back"),
    },
    "line unanswered, CONFIRMED": {
        "reply that asks": ("asks", "confirmed"),
        "reply that does not": ("reply", "confirmed"),
        "nothing": ("confirmation", "confirmed"),
        "confirm": ("add_on_price_line", "confirmed"),
        "add, not priced": ("add_on_price_line", "confirmed"),
        "add, priced": ("read_back", "read_back"),
        "say_price of an add-on": ("add_on_price_line", "confirmed"),
        "caller_asked": ("no_one_available", "confirmed"),
        "off-menu alone": ("off_menu", "confirmed"),
        "vehicle change": ("read_back", "read_back"),
        "package change": ("read_back", "read_back"),
    },
    "READ_BACK": {
        "reply that asks": ("asks", "read_back"),
        "reply that does not": ("reply", "read_back"),
        "nothing": ("confirm_question", "read_back"),
        "confirm": ("confirmation", "confirmed"),
        "add, not priced": ("add_on_price_line", "collecting"),
        "add, priced": ("read_back", "read_back"),
        "say_price of an add-on": ("add_on_price_line", "collecting"),
        "caller_asked": ("no_one_available", "read_back"),
        "off-menu alone": ("off_menu", "read_back"),
        "vehicle change": ("read_back", "read_back"),
        "package change": ("read_back", "read_back"),
    },
    "CONFIRMED": {
        "reply that asks": ("asks", "confirmed"),
        "reply that does not": ("reply", "confirmed"),
        "nothing": ("all_set", "confirmed"),
        "confirm": ("all_set", "confirmed"),
        "add, not priced": ("add_on_price_line", "confirmed"),
        "add, priced": ("read_back", "read_back"),
        "say_price of an add-on": ("add_on_price_line", "confirmed"),
        "caller_asked": ("no_one_available", "confirmed"),
        "off-menu alone": ("off_menu", "confirmed"),
        "vehicle change": ("read_back", "read_back"),
        "package change": ("read_back", "read_back"),
    },
}

# The cells in which a hold ends or the add-on price question is emptied: the
# last question sent, and whether a `confirm` in the next response is accepted.
SETTLED = {
    ("held, COLLECTING", "reply that does not"): ("read_back", True),
    ("held, COLLECTING", "nothing"): ("read_back", True),
    ("held, COLLECTING", "confirm"): ("read_back", True),
    ("held, COLLECTING", "add, priced"): ("read_back", True),
    ("held, COLLECTING", "caller_asked"): ("read_back", True),
    ("held, COLLECTING", "off-menu alone"): ("read_back", True),
    ("held, COLLECTING", "vehicle change"): ("read_back", True),
    ("held, COLLECTING", "package change"): ("read_back", True),
    ("held, READ_BACK", "reply that does not"): ("confirm_question", True),
    ("held, READ_BACK", "nothing"): ("confirm_question", True),
    ("held, READ_BACK", "confirm"): ("confirm_question", True),
    ("held, READ_BACK", "add, priced"): ("read_back", True),
    ("held, READ_BACK", "caller_asked"): ("confirm_question", True),
    ("held, READ_BACK", "off-menu alone"): ("confirm_question", True),
    ("held, READ_BACK", "vehicle change"): ("read_back", True),
    ("held, READ_BACK", "package change"): ("read_back", True),
    ("held, CONFIRMED", "reply that does not"): ("asks", False),
    ("held, CONFIRMED", "nothing"): ("confirmation", False),
    ("held, CONFIRMED", "confirm"): ("confirmation", False),
    ("held, CONFIRMED", "add, priced"): ("read_back", True),
    ("held, CONFIRMED", "caller_asked"): ("asks", False),
    ("held, CONFIRMED", "off-menu alone"): ("asks", False),
    ("held, CONFIRMED", "vehicle change"): ("read_back", True),
    ("held, CONFIRMED", "package change"): ("read_back", True),
    ("line unanswered, COLLECTING", "reply that does not"): ("read_back", True),
    ("line unanswered, COLLECTING", "nothing"): ("read_back", True),
    ("line unanswered, COLLECTING", "add, priced"): ("read_back", True),
    ("line unanswered, COLLECTING", "caller_asked"): ("read_back", True),
    ("line unanswered, COLLECTING", "off-menu alone"): ("read_back", True),
    ("line unanswered, COLLECTING", "vehicle change"): ("read_back", True),
    ("line unanswered, COLLECTING", "package change"): ("read_back", True),
    ("line unanswered, CONFIRMED", "reply that does not"): ("add_on_price_line", False),
    ("line unanswered, CONFIRMED", "nothing"): ("confirmation", False),
    ("line unanswered, CONFIRMED", "add, priced"): ("read_back", True),
    ("line unanswered, CONFIRMED", "caller_asked"): ("add_on_price_line", False),
    ("line unanswered, CONFIRMED", "off-menu alone"): ("add_on_price_line", False),
    ("line unanswered, CONFIRMED", "vehicle change"): ("read_back", True),
    ("line unanswered, CONFIRMED", "package change"): ("read_back", True),
}


CELLS = [(state, response) for state in STATES for response in RESPONSES]


def test_the_table_names_every_state_and_every_response():
    assert set(TABLE) == set(STATES) and len(STATES) == 11
    for state, row in TABLE.items():
        assert set(row) == set(RESPONSES), state
    assert len(RESPONSES) == 11 and len(CELLS) == 121
    assert set(SETTLED) <= set(CELLS)


@pytest.mark.parametrize(("state", "response"), CELLS, ids=[" | ".join(cell) for cell in CELLS])
def test_no_response_is_answered_with_silence_and_each_leaves_the_state_named(state, response):
    lines, after, settled, last, confirms = walk(state, response)
    assert lines, "nothing was sent"
    assert (" + ".join(lines), after) == TABLE[state][response]
    assert settled == ((state, response) in SETTLED)
    if settled:
        assert (last, confirms) == SETTLED[state, response]


def test_a_yes_confirms_only_after_the_read_backs_or_the_confirm_question():
    """Every cell that ends a hold or empties the question, read as one rule:
    the next `confirm` is accepted when the cell leaves `READ_BACK`, and there
    the last question sent is the read-back's or the confirm question."""
    for (state, response), (last, confirms) in SETTLED.items():
        after = TABLE[state][response][1]
        assert confirms == (after == State.READ_BACK.value), (state, response)
        if confirms:
            assert last in (K.READ_BACK.value, K.CONFIRM_QUESTION.value), (state, response)
    # Both kinds of last question occur, and each question that does not confirm.
    assert {last for last, _ in SETTLED.values()} == {
        "read_back",
        "confirm_question",
        "asks",
        "add_on_price_line",
        "confirmation",
    }


ADDED = "Great, I've added it."


@pytest.mark.parametrize("state", [s for s in STATES if s.startswith(("held", "line unanswered"))])
def test_a_confirm_beside_a_reply_is_heard_as_the_confirm_alone(state):
    """A yes to the other question sent as `confirm`, with a reply that says
    something was added: the reply is neither spoken nor shown to the model,
    and the caller hears what the cell for `confirm` names."""
    call = STATES[state]()
    says = call.turn([Confirm(call.session.version)], ADDED)
    assert says, "nothing was sent"
    assert all(ADDED not in s.text for s in call.sent)
    assert all(ADDED not in getattr(event, "text", "") for event in call.session.view)
    assert " + ".join(s.kind.value for s in says) == TABLE[state]["confirm"][0]
    assert call.session.state.value == TABLE[state]["confirm"][1]
