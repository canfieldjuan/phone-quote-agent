"""Contract section 12 item 5: the money channel. The model view is built from
typed events with no field for an amount, templated money appears there only
as a marker, `say_price` answers from the template, and the backstop holds
back money-shaped model sentences."""

import dataclasses
import typing
from itertools import combinations

import pytest

from phone_quote_agent import model_view
from phone_quote_agent.amounts import amount_words
from phone_quote_agent.model_view import (
    CallerSpeech,
    FixedLineSpoken,
    ModelReply,
    PriceSpoken,
    ProposalOutcome,
    QuoteRead,
    Reason,
    menu_view,
)
from phone_quote_agent.money_shape import is_money_shaped
from phone_quote_agent.opening import OPENING_LINE
from phone_quote_agent.pricing import item_price, quote
from phone_quote_agent.quote_form import Selection
from phone_quote_agent.reply_screen import screen_reply, split_sentences
from phone_quote_agent.session import (
    AddAddOn,
    CallSession,
    Confirm,
    DeclineOffMenu,
    Lines,
    ProposalResult,
    Say,
    SayPrice,
    SetPackage,
    SetVehicleClass,
    SpeechKind,
    State,
    Timing,
)
from phone_quote_agent.spoken_lines import price_text

OPENING = OPENING_LINE  # 6.7: fixed text, the session's own
ASK_VEHICLE = "What kind of vehicle do you have?"
NEUTRAL = "I can't speak to that here."
OFF_MENU = "I can't quote that."


class Call:
    def __init__(self, menu):
        self.menu = menu
        self.session = CallSession(
            "CA-test",
            menu,
            Lines(
                off_menu=OFF_MENU,
                read_back_failed="A person will help you.",
                one_moment="One moment.",
                ask_vehicle=ASK_VEHICLE,
                neutral=NEUTRAL,
            ),
            Timing(reply_deadline_seconds=4.0),
        )
        self.session.start()
        self.sent: list[Say] = []
        self.effects: list = []
        self.hear(OPENING)

    def _take(self, effects):
        self.effects += effects
        self.sent += [e for e in effects if isinstance(e, Say)]
        return effects

    def hear(self, text):
        self._take(self.session.on_tokens_played(text))
        self._take(self.session.on_agent_speaking_off())

    def turn(self, caller_text, proposals, reply=None):
        """One caller turn answered by the model; every line it causes is heard."""
        self._take(self.session.on_client_speaking_on())
        self._take(self.session.on_prompt(caller_text, last=True))
        before = len(self.sent)
        self._take(self.session.on_model_result(self.session.turn, 1, proposals, reply))
        heard = before
        while heard < len(self.sent):
            self.hear(self.sent[heard].text)
            heard += 1
        return self.sent[before:]


@pytest.fixture
def call(menu):
    return Call(menu)


def _kinds(says):
    return [s.kind for s in says]


# --- (a) types and menu view ----------------------------------------------------------

AMOUNT_NAMES = ("cent", "price", "amount", "total", "cost", "dollar", "money")


def test_no_event_type_has_a_field_for_an_amount():
    event_types = typing.get_args(model_view.ViewEvent)
    assert len(event_types) == 6
    # Every int field is one of these counters; none of them is money.
    allowed_ints = {"turn", "index", "version"}
    for event_type in event_types:
        for field in dataclasses.fields(event_type):
            assert not any(word in field.name for word in AMOUNT_NAMES), (event_type, field.name)
            assert field.type in ("int", "str", "bool", "Reason"), (event_type, field.name)
            if field.type == "int":
                assert field.name in allowed_ints, (event_type, field.name)


def test_a_proposal_reason_is_a_closed_type_not_free_text():
    (field,) = [f for f in dataclasses.fields(ProposalOutcome) if f.name == "reason"]
    assert typing.get_type_hints(ProposalOutcome)["reason"] is Reason
    assert typing.get_type_hints(ProposalResult)["reason"] is Reason
    assert field.type == "Reason"
    for reason in Reason:
        assert not is_money_shaped(reason.value)
        assert not any(ch.isdigit() for ch in reason.value)
    with pytest.raises(ValueError):
        Reason("Full detail is one hundred seventy dollars")


def test_every_reason_of_a_full_call_is_a_reason_member_not_a_plain_string(call):
    _full_call(call)
    call.turn("Add clay bar.", [AddAddOn("clay_wax"), AddAddOn("clay_wax"), AddAddOn("boat")])
    outcomes = [e for e in call.session.view if isinstance(e, ProposalOutcome)]
    results = [e for e in call.effects if isinstance(e, ProposalResult)]
    assert len(outcomes) == len(results) == 10
    assert [e.reason for e in outcomes] == [e.reason for e in results]
    for event in (*outcomes, *results):
        assert type(event.reason) is Reason, event
    assert {e.reason for e in outcomes} >= {
        Reason.CHANGED,
        Reason.NO_OP,
        Reason.NOT_IN_MENU,
        Reason.CONFIRMED,
        Reason.OFF_MENU_LINE,
        Reason.ASKED_FOR_VEHICLE,
        Reason.PRICE_ANSWER,
    }


def test_menu_view_holds_ids_labels_and_descriptions_and_no_prices(menu):
    view = menu_view(menu)
    assert [f.name for f in dataclasses.fields(view)] == ["vehicle_classes", "packages", "add_ons"]
    for group, source in (
        (view.vehicle_classes, menu.vehicle_classes),
        (view.packages, menu.packages),
        (view.add_ons, menu.add_ons),
    ):
        assert [(i.id, i.label, i.description) for i in group] == [
            (i.id, i.label, i.description) for i in source
        ]
        for item in group:
            assert [f.name for f in dataclasses.fields(item)] == ["id", "label", "description"]
    assert not any(ch.isdigit() for ch in repr(view))


# --- (a) and (b): a full scripted call ---------------------------------------------------


def _every_amount(menu) -> set[int]:
    amounts = set()
    add_ons = [a.id for a in menu.add_ons]
    for vehicle in menu.vehicle_class_ids():
        for item in (*menu.package_ids(), *add_ons):
            amounts.add(item_price(item, vehicle, menu))
        for package in menu.package_ids():
            for size in range(len(add_ons) + 1):
                for subset in combinations(add_ons, size):
                    amounts.add(
                        quote(Selection(vehicle, package, frozenset(subset)), menu).total_cents
                    )
    return amounts


def _full_call(call):
    call.turn("How much is pet hair removal?", [SayPrice("pet_hair")], "Sure.")
    call.turn("An SUV.", [SetVehicleClass("suv"), SayPrice("pet_hair")])
    call.turn("Full detail with pet hair.", [SetPackage("full"), AddAddOn("pet_hair")], "Got it.")
    call.turn("Do you do boats?", [DeclineOffMenu()])
    call.turn("So a hundred bucks?", [], "That is 100 dollars. Let me read it again.")
    call.turn("Yes.", [Confirm(call.session.version)], "Great.")


def test_view_of_a_full_scripted_call_holds_no_amount(call, menu):
    _full_call(call)
    assert call.session.state is State.CONFIRMED
    spoken_amounts = {amount_words(cents) for cents in _every_amount(menu)}
    money_says = [s for s in call.sent if s.kind in (SpeechKind.READ_BACK, SpeechKind.PRICE)]
    assert len(money_says) >= 2 and all(is_money_shaped(s.text) for s in money_says)

    for event in call.session.view:
        if isinstance(event, CallerSpeech):
            continue  # the caller's own words, passed through as transcribed (I9)
        for field in dataclasses.fields(event):
            value = getattr(event, field.name)
            if isinstance(value, str):
                assert not is_money_shaped(value), event
                assert not any(words in value for words in spoken_amounts), event
                assert not any(ch.isdigit() for ch in value), event
    for say in money_says:
        assert say.text not in repr(call.session.view)


def test_templated_money_appears_in_the_view_only_as_its_marker(call):
    _full_call(call)
    view = call.session.view
    assert view[0] == FixedLineSpoken("opening")
    assert PriceSpoken("pet_hair", "suv") in view
    read_backs = [s for s in call.sent if s.kind is SpeechKind.READ_BACK]
    assert [e for e in view if isinstance(e, QuoteRead)] == [QuoteRead(call.session.version)] * len(
        read_backs
    )
    prices = [s for s in call.sent if s.kind is SpeechKind.PRICE]
    assert len([e for e in view if isinstance(e, PriceSpoken)]) == len(prices) == 1
    assert [e.line for e in view if isinstance(e, FixedLineSpoken)] == [
        "opening",
        "ask_vehicle",
        "off_menu",
        "neutral",
    ]
    assert [e for e in view if isinstance(e, CallerSpeech)][0] == CallerSpeech(
        1, "How much is pet hair removal?"
    )
    assert CallerSpeech(5, "So a hundred bucks?") in view
    assert [e.text for e in view if isinstance(e, ModelReply)] == [
        "Sure.",
        "Got it.",
        "Let me read it again.",
        "Great.",
    ]
    outcomes = [e for e in view if isinstance(e, ProposalOutcome)]
    assert [(e.turn, e.index, e.accepted) for e in outcomes] == [
        (1, 0, True),
        (2, 0, True),
        (2, 1, True),
        (3, 0, True),
        (3, 1, True),
        (4, 0, True),
        (6, 0, True),
    ]


def test_events_are_recorded_when_sent_not_when_played(call):
    call.session.on_client_speaking_on()
    call.session.on_prompt("An SUV, full detail.", last=True)
    call.session.on_model_result(1, 1, [SetVehicleClass("suv"), SetPackage("full")], "Okay.")
    # "Okay." has been sent and not yet reported played; the read-back waits behind it.
    assert ModelReply(1, "Okay.") in call.session.view
    assert not any(isinstance(e, QuoteRead) for e in call.session.view)
    call.session.on_tokens_played("Okay.")
    call.session.on_agent_speaking_off()
    assert call.session.view[-1] == QuoteRead(2)  # two changes, so version 2
    assert call.session.state is State.COLLECTING  # sent, not yet heard


def test_proposal_reasons_come_from_fixed_text_not_from_menu_data_or_prices(call):
    call.turn("x", [SetVehicleClass("boat"), SayPrice("suv"), Confirm(7), SayPrice(None)])
    reasons = [e.reason for e in call.session.view if isinstance(e, ProposalOutcome)]
    assert all(type(reason) is Reason for reason in reasons)
    assert reasons == [
        Reason.NOT_IN_MENU,
        Reason.NOT_PRICED_ITEM,
        Reason.NOTHING_HEARD,
        Reason.NOT_PRICED_ITEM,
    ]


# --- (d) say_price ---------------------------------------------------------------------


def test_say_price_with_a_vehicle_speaks_the_template(call, menu):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    says = call.turn("How much is clay bar?", [SayPrice("clay_wax")])
    assert _kinds(says) == [SpeechKind.PRICE]
    assert says[0].text == price_text(
        menu.label("clay_wax"), "SUV", item_price("clay_wax", "suv", menu)
    )
    assert call.session.view[-1] == PriceSpoken("clay_wax", "suv")
    assert call.session.selection == Selection("suv", None, frozenset())


def test_say_price_for_a_package_not_in_the_selection(call, menu):
    call.turn("A van, exterior.", [SetVehicleClass("van"), SetPackage("exterior")])
    version = call.session.version
    says = call.turn("And the full detail?", [SayPrice("full")])
    assert says[0].text == price_text(
        menu.label("full"), menu.label("van"), item_price("full", "van", menu)
    )
    assert call.session.selection.package == "exterior"
    assert call.session.version == version


def test_set_vehicle_class_then_say_price_in_one_response(call, menu):
    says = call.turn("Pet hair on a truck?", [SetVehicleClass("truck"), SayPrice("pet_hair")])
    assert _kinds(says) == [SpeechKind.PRICE]
    assert amount_words(item_price("pet_hair", "truck", menu)) in says[0].text
    assert PriceSpoken("pet_hair", "truck") in call.session.view


def test_say_price_before_the_vehicle_in_one_response_asks_for_it(call):
    says = call.turn("Pet hair on a truck?", [SayPrice("pet_hair"), SetVehicleClass("truck")])
    assert _kinds(says) == [SpeechKind.ASK_VEHICLE]


def test_say_price_with_no_vehicle_asks_for_it_and_speaks_no_amount(call):
    says = call.turn("How much is odor treatment?", [SayPrice("odor_treatment")])
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.ASK_VEHICLE, ASK_VEHICLE)]
    assert call.session.view[-2:] == [
        ProposalOutcome(1, 0, True, "asked for the vehicle"),
        FixedLineSpoken("ask_vehicle"),
    ]
    assert not any(isinstance(e, PriceSpoken) for e in call.session.view)
    assert call.session.version == 0


def test_each_say_price_with_no_vehicle_asks(call):
    says = call.turn("Pet hair and clay bar?", [SayPrice("pet_hair"), SayPrice("clay_wax")])
    assert _kinds(says) == [SpeechKind.ASK_VEHICLE, SpeechKind.ASK_VEHICLE]


@pytest.mark.parametrize("bad", ["suv", "boat", "", None, 3, ["pet_hair"], "PET_HAIR"])
def test_say_price_for_anything_but_a_package_or_add_on_is_rejected(call, bad):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    says = call.turn("How much?", [SayPrice(bad)])
    assert says == []
    assert call.session.view[-1] == ProposalOutcome(
        2, 0, False, "item is not a package or an add-on"
    )


def _to_read_back_state(call):
    call.turn("An SUV, full detail.", [SetVehicleClass("suv"), SetPackage("full")])
    assert call.session.state is State.READ_BACK
    return call.session.version


def test_say_price_in_read_back_changes_nothing(call):
    version = _to_read_back_state(call)
    says = call.turn("What would pet hair add?", [SayPrice("pet_hair")])
    assert _kinds(says) == [SpeechKind.PRICE]
    assert call.session.state is State.READ_BACK
    assert call.session.state_version == version == call.session.version
    assert call.session.pending_read_back is None
    assert call.session.snapshots == {}
    # A yes after the price answer still confirms the quote that was heard in full.
    call.turn("Yes.", [Confirm(version)])
    assert call.session.state is State.CONFIRMED


def test_a_price_answer_is_not_a_read_back(call):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    call.turn("How much is the full detail?", [SayPrice("full")])
    assert call.session.state is State.COLLECTING and call.session.state_version is None
    call.turn("Yes.", [Confirm(call.session.version)])
    assert call.session.state is State.COLLECTING
    assert call.session.view[-1] == ProposalOutcome(3, 0, False, "no quote has been heard in full")


def test_say_price_in_confirmed_changes_nothing(call):
    version = _to_read_back_state(call)
    call.turn("Yes.", [Confirm(version)])
    snapshot = call.session.snapshots[version]
    says = call.turn("What is odor treatment?", [SayPrice("odor_treatment")])
    assert _kinds(says) == [SpeechKind.PRICE]
    assert call.session.state is State.CONFIRMED
    assert call.session.version == version
    assert call.session.snapshots == {version: snapshot}


# --- (c) and (e) the backstop ------------------------------------------------------------


@pytest.mark.parametrize(
    "trigger",
    [
        "That is $50.",
        "That is 50 dollars.",
        "One dollar.",
        "About 20 bucks.",
        "A buck or so.",
        "Fifty cents more.",
        "One cent.",
        "It is 40 DOLLARS.",
        "That is €50.",
        "That is £50.",
    ],
)
def test_backstop_holds_back_a_sentence_for_each_trigger(call, trigger):
    says = call.turn("x", [], f"Okay. {trigger} Anything else?")
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.MODEL_REPLY, "Okay. Anything else?"),
        (SpeechKind.NEUTRAL, NEUTRAL),
    ]


@pytest.mark.parametrize(
    "plain",
    [
        "A 2019 Tahoe, got it.",
        "You have 2 vehicles and 3 add-ons, right?",
        "That is 100 percent hand done.",
        "The buckle and the accent trim are included.",
    ],
)
def test_backstop_passes_plain_numbers_and_lookalikes(call, plain):
    says = call.turn("x", [], plain)
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.MODEL_REPLY, plain)]
    assert ModelReply(1, plain) in call.session.view


def test_two_held_back_sentences_and_one_plain_speak_the_neutral_line_once(call):
    says = call.turn("x", [], "That is 50 dollars. I will note the SUV. Or 60 bucks with wax!")
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.MODEL_REPLY, "I will note the SUV."),
        (SpeechKind.NEUTRAL, NEUTRAL),
    ]
    assert call.session.view[-2:] == [
        ModelReply(1, "I will note the SUV."),
        FixedLineSpoken("neutral"),
    ]
    everything = repr(call.session.view) + repr(call.sent)
    assert "50 dollars" not in everything and "60 bucks" not in everything


def test_a_full_stop_inside_a_number_does_not_split_the_sentence(call):
    says = call.turn("x", [], "It is 1.50 dollars. Okay.")
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.MODEL_REPLY, "Okay."),
        (SpeechKind.NEUTRAL, NEUTRAL),
    ]
    assert "1" not in "".join(s.text for s in says)


def test_a_reply_that_is_all_money_speaks_only_the_neutral_line(call):
    says = call.turn("x", [], "That would be 80 dollars.")
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.NEUTRAL, NEUTRAL)]
    assert not any(isinstance(e, ModelReply) for e in call.session.view)


@pytest.mark.parametrize("empty", [None, "", "   ", "\n\n"])
def test_an_empty_reply_speaks_nothing(call, empty):
    assert call.turn("x", [], empty) == []
    assert call.session.view[-1] == CallerSpeech(1, "x")


def test_templates_and_fixed_lines_are_not_screened(call):
    says = call.turn("An SUV.", [SetVehicleClass("suv"), SayPrice("full")])
    assert _kinds(says) == [SpeechKind.PRICE] and is_money_shaped(says[0].text)


@pytest.mark.parametrize(
    ("text", "sentences"),
    [
        ("One. Two! Three? Four", ["One.", "Two!", "Three?", "Four"]),
        ("It is 1.50 dollars. Okay.", ["It is 1.50 dollars.", "Okay."]),
        ("Line one\nline two\r\nline three", ["Line one", "line two", "line three"]),
        ("No end mark", ["No end mark"]),
        ("  Spaces.   After.  ", ["Spaces.", "After."]),
        ("approx. 50 dollars", ["approx.", "50 dollars"]),
        ("Wait... what?", ["Wait...", "what?"]),
        ("", []),
        (" \n ", []),
    ],
)
def test_split_sentences(text, sentences):
    assert split_sentences(text) == sentences


def test_screen_reply_joins_what_is_left_with_single_spaces():
    screened = screen_reply("A.\nThat is 5 bucks.\n\nB!   C?")
    assert (screened.text, screened.held_back) == ("A. B! C?", True)
    assert screen_reply("A. B.") == screen_reply("A.   B.")
    assert screen_reply("A. B.").held_back is False
    assert screen_reply("approx. 50 dollars").text == "approx."


# --- (f) order of speech -----------------------------------------------------------------


def test_order_reply_text_then_neutral_then_proposal_lines_then_read_back(call):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    says = call.turn(
        "Full detail. Boats? And how much is pet hair?",
        [SayPrice("pet_hair"), DeclineOffMenu(), SetPackage("full"), SayPrice("clay_wax")],
        "Sure thing. That is 40 dollars.",
    )
    assert _kinds(says) == [
        SpeechKind.MODEL_REPLY,
        SpeechKind.NEUTRAL,
        SpeechKind.PRICE,
        SpeechKind.OFF_MENU,
        SpeechKind.PRICE,
        SpeechKind.READ_BACK,
    ]
    assert says[0].text == "Sure thing."
    assert "Pet hair" in says[2].text and "Clay bar" in says[4].text
    assert call.session.state is State.READ_BACK
