"""Contract section 12 item 5: the money channel. The model view is built from
typed events with no field for an amount, templated money appears there only
as a marker, `say_price` answers from the template, and the backstop holds
back money-shaped model sentences."""

import dataclasses
import json
import typing
from itertools import combinations
from pathlib import Path

import pytest

from phone_quote_agent import model_view
from phone_quote_agent.amounts import amount_words
from phone_quote_agent.menu import load_menu, parse_menu
from phone_quote_agent.model_view import (
    AddOnsOffered,
    CallerSpeech,
    ChangeAcknowledged,
    CurrentQuote,
    FixedLineSpoken,
    ModelReply,
    PriceLineSpoken,
    PriceSpoken,
    ProposalOutcome,
    QuoteConfirmed,
    QuoteRead,
    Reason,
    RecordedProposal,
    SelectionView,
    menu_view,
)
from phone_quote_agent.model_view import ProposalName as N
from phone_quote_agent.money_shape import is_money_shaped
from phone_quote_agent.opening import opening_line
from phone_quote_agent.pricing import item_price, quote
from phone_quote_agent.quote_form import Selection
from phone_quote_agent.reply_screen import (
    ScreenedReply,
    names_the_caller,
    remove_notes,
    screen_reply,
    split_sentences,
)
from phone_quote_agent.session import (
    MODEL_HANDOFF_REASONS,
    AddAddOn,
    AddOnOffer,
    CallSession,
    Confirm,
    DeclineOffMenu,
    DidYouMean,
    Lines,
    PriceLine,
    ProposalResult,
    RemoveAddOn,
    RequestHandoff,
    Say,
    SayPrice,
    SetPackage,
    SetVehicleClass,
    SpeechKind,
    State,
    Timing,
)
from phone_quote_agent.spoken_lines import (
    add_on_question,
    change_acknowledgement,
    package_question,
    price_line,
    price_text,
    read_back_text,
)

MENU_PATH = Path(__file__).resolve().parent.parent / "config" / "menu.json"
# 6.7: the session's own opening line, for the sample menu's business.
OPENING = opening_line(load_menu(MENU_PATH).business_name)
ASK_VEHICLE = "What kind of vehicle are we working with?"
NEUTRAL = "I can't speak to that here."
OFF_MENU = "I can't quote that."
OFF_MENU_CHANGED = "I can't quote that here."


class Call:
    def __init__(self, menu):
        self.menu = menu
        self.session = CallSession(
            "CA-test",
            menu,
            Lines(
                off_menu=OFF_MENU,
                off_menu_changed=OFF_MENU_CHANGED,
                read_back_failed="Please call again.",
                cannot_help="Sorry, I cannot help further on this call.",
                no_one_available="No one is available right now.",
                confirm_question="Is that quote right?",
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


GOT_SUV = "Got it, your SUV."


def _with_an_suv(call):
    """A vehicle class and no package. A response applied here that changes
    nothing has its reply text spoken, so the rules about spoken reply text
    are shown from this point (section 12 item 28 (e))."""
    says = call.turn("An SUV.", [SetVehicleClass("suv")])
    assert _kinds(says) == [SpeechKind.CHANGE_ACKNOWLEDGED, SpeechKind.ASK_PACKAGE]


def _outcomes(call):
    return [e for e in call.session.view if isinstance(e, ProposalOutcome)]


# --- (a) types and menu view ----------------------------------------------------------

AMOUNT_NAMES = ("cent", "price", "amount", "total", "cost", "dollar", "money")


def test_no_event_type_has_a_field_for_an_amount():
    event_types = typing.get_args(model_view.ViewEvent)
    assert len(event_types) == 14
    # Every int field is one of these counters; none of them is money.
    allowed_ints = {"turn", "index", "version"}
    for event_type in event_types:
        for field in dataclasses.fields(event_type):
            assert not any(word in field.name for word in AMOUNT_NAMES), (event_type, field.name)
            assert field.type in (
                "int",
                "str",
                # The caller's name for the vehicle: their own words, admitted
                # by a check that refuses money words and number words.
                "str | None",
                "bool",
                # Whether a name was used, or none was sent: no amount.
                "bool | None",
                "Reason",
                "RecordedProposal",
                "SelectionView",
                "tuple[str, ...]",
            ), (
                event_type,
                field.name,
            )
            if field.type == "int":
                assert field.name in allowed_ints, (event_type, field.name)
    # 6.3: the recorded proposal is a name from a closed type and one argument,
    # whose int is a version number (5 (g) checks each value against its set).
    hints = typing.get_type_hints(model_view.RecordedProposal)
    assert hints == {"name": model_view.ProposalName | None, "argument": str | int | None}
    # 6.3, "The current quote": a selection is menu ids only, with no number.
    assert typing.get_type_hints(model_view.SelectionView) == {
        "vehicle_class": str | None,
        "package": str | None,
        "add_ons": tuple[str, ...],
    }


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
    # Held back until its price is heard, then added (6.3).
    for said in ("Add clay bar.", "Yes, add it."):
        call.turn(said, [AddAddOn("clay_wax"), AddAddOn("clay_wax"), AddAddOn("boat")])
    outcomes = [e for e in call.session.view if isinstance(e, ProposalOutcome)]
    results = [e for e in call.effects if isinstance(e, ProposalResult)]
    assert len(outcomes) == len(results) == 13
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
        Reason.PRICE_TOLD_FIRST,
    }


def test_menu_view_holds_ids_labels_and_descriptions_and_no_prices(menu):
    view = menu_view(menu)
    assert [f.name for f in dataclasses.fields(view)] == [
        "business_name",
        "vehicle_classes",
        "packages",
        "add_ons",
    ]
    # The name is checked not money-shaped at menu load (section 3).
    assert view.business_name == menu.business_name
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
        values = [getattr(event, field.name) for field in dataclasses.fields(event)]
        if isinstance(event, ProposalOutcome):
            values.append(event.proposal.argument)  # (g): the recorded argument too
        if isinstance(event, CurrentQuote | QuoteRead):
            # (l): a selection's ids too
            chosen = event.selection
            values += [chosen.vehicle_class, chosen.package, *chosen.add_ons]
        for value in values:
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
    read = SelectionView("suv", "full", ("pet_hair",))
    assert [e for e in view if isinstance(e, QuoteRead)] == [
        QuoteRead(call.session.version, read)
    ] * len(read_backs)
    prices = [s for s in call.sent if s.kind is SpeechKind.PRICE]
    assert len([e for e in view if isinstance(e, PriceSpoken)]) == len(prices) == 1
    assert [e.line for e in view if isinstance(e, FixedLineSpoken)] == [
        "opening",
        "ask_vehicle",
        "ask_package",  # turn 2 set the vehicle and wrote no reply (6.3, next question)
        "off_menu",
        "neutral",
    ]
    assert [e for e in view if isinstance(e, CallerSpeech)][0] == CallerSpeech(
        1, "How much is pet hair removal?"
    )
    assert CallerSpeech(5, "So a hundred bucks?") in view
    # Turn 3 completed the quote, so its "Got it." was not spoken (6.3).
    # Turn 6 confirmed, so its "Great." was not spoken either: the
    # confirmation line answered, recorded with its version and no amount.
    assert [e.text for e in view if isinstance(e, ModelReply)] == [
        "Sure.",
        "Let me read it again.",
    ]
    assert [e for e in view if isinstance(e, QuoteConfirmed)] == [
        QuoteConfirmed(call.session.version)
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
    take = call._take
    take(call.session.on_client_speaking_on())
    take(call.session.on_prompt("An SUV, full detail.", last=True))
    take(
        call.session.on_model_result(
            1, 1, [SetVehicleClass("suv"), SetPackage("full"), SayPrice("pet_hair")], "Okay."
        )
    )
    # The price answer has been sent and not yet reported played; the price
    # line, in the read-back's place, waits behind it. The response
    # completed the quote, so its "Okay." is not spoken (6.3).
    assert [s.kind for s in call.sent] == [SpeechKind.PRICE]
    assert PriceSpoken("pet_hair", "suv") in call.session.view
    assert not any(isinstance(e, PriceLineSpoken) for e in call.session.view)
    take(call.session.on_tokens_played(call.sent[-1].text))
    take(call.session.on_agent_speaking_off())
    spoken = PriceLineSpoken(SelectionView("suv", "full", ()))
    assert call.session.view[-1] == spoken  # sent, not yet heard
    assert not any(isinstance(e, AddOnsOffered) for e in call.session.view)
    call.hear(call.sent[-1].text)
    take(call.session.on_client_speaking_on())
    take(call.session.on_prompt("Sounds good.", last=True))
    take(call.session.on_model_result(2, 1, [], None))
    offered = AddOnsOffered(call.menu.add_on_offers["full"])
    assert call.session.view[-1] == offered  # sent, not yet heard
    call.hear(call.sent[-1].text)
    # The caller's answer; "Fine." waits ahead of the read-back.
    take(call.session.on_client_speaking_on())
    take(call.session.on_prompt("No, that's all.", last=True))
    take(call.session.on_model_result(3, 1, [], "Fine."))
    assert ModelReply(3, "Fine.") in call.session.view
    assert not any(isinstance(e, QuoteRead) for e in call.session.view)
    take(call.session.on_tokens_played("Fine."))
    take(call.session.on_agent_speaking_off())
    # Two changes, so version 2, stating what it reads.
    assert call.session.view[-1] == QuoteRead(2, SelectionView("suv", "full", ()))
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
    # No reply text and no package yet, so the package question follows (6.3).
    assert _kinds(says) == [SpeechKind.PRICE, SpeechKind.ASK_PACKAGE]
    assert says[0].text == price_text(
        menu.label("clay_wax"), "SUV", item_price("clay_wax", "suv", menu)
    )
    assert call.session.view[-2:] == [
        PriceSpoken("clay_wax", "suv"),
        FixedLineSpoken("ask_package"),
    ]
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
    assert _kinds(says) == [
        SpeechKind.CHANGE_ACKNOWLEDGED,
        SpeechKind.PRICE,
        SpeechKind.ASK_PACKAGE,
    ]
    assert says[0].text == "Got it, your pickup truck."
    assert amount_words(item_price("pet_hair", "truck", menu)) in says[1].text
    assert PriceSpoken("pet_hair", "truck") in call.session.view


@pytest.mark.parametrize("vehicle_first", [True, False], ids=["vehicle-first", "price-first"])
def test_say_price_beside_the_vehicle_in_one_response_is_priced_for_that_vehicle(
    call, vehicle_first
):
    """6.3, "Two proposals in one response": a price answer is built with the
    vehicle class the response leaves, wherever its `say_price` stands."""
    proposals = [SayPrice("pet_hair"), SetVehicleClass("truck")]
    says = call.turn("Pet hair on a truck?", proposals[::-1] if vehicle_first else proposals)
    assert _kinds(says) == [
        SpeechKind.CHANGE_ACKNOWLEDGED,
        SpeechKind.PRICE,
        SpeechKind.ASK_PACKAGE,
    ]
    assert says[1].text == "Pet hair removal for your pickup truck is forty dollars."


def test_say_price_with_no_vehicle_asks_for_it_and_speaks_no_amount(call):
    says = call.turn("How much is odor treatment?", [SayPrice("odor_treatment")])
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.ASK_VEHICLE, ASK_VEHICLE)]
    assert call.session.view[-2:] == [
        ProposalOutcome(
            1, 0, RecordedProposal(N.SAY_PRICE, "odor_treatment"), True, Reason.ASKED_FOR_VEHICLE
        ),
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
    # Nothing is spoken for the rejected proposal; only the next question (6.3).
    assert _kinds(says) == [SpeechKind.ASK_PACKAGE]
    # "suv" is a menu id, so it is recorded; the rest are outside every closed set.
    recorded = RecordedProposal(N.SAY_PRICE, "suv" if bad == "suv" else None)
    assert _outcomes(call)[-1] == ProposalOutcome(
        2, 0, recorded, False, "item is not a package or an add-on"
    )


def _to_read_back_state(call):
    call.turn("An SUV, full detail.", [SetVehicleClass("suv"), SetPackage("full")])
    call.turn("Sounds good.", [])  # the price line's answer (6.2 rule 2)
    call.turn("No, that's all.", [])  # the add-on question's answer
    assert call.session.state is State.READ_BACK
    return call.session.version


def test_say_price_in_read_back_changes_nothing(call):
    version = _to_read_back_state(call)
    says = call.turn("What would just the exterior be?", [SayPrice("exterior")])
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
    assert _outcomes(call)[-1] == ProposalOutcome(
        3, 0, RecordedProposal(N.CONFIRM, 1), False, "no quote has been heard in full"
    )


@pytest.mark.parametrize(
    ("item", "kind"),
    [("exterior", SpeechKind.PRICE), ("odor_treatment", SpeechKind.ADD_ON_PRICE_LINE)],
)
def test_say_price_in_confirmed_changes_nothing(call, item, kind):
    """The add-on price line leaves `CONFIRMED` as it is too (6.3)."""
    version = _to_read_back_state(call)
    call.turn("Yes.", [Confirm(version)])
    snapshot = call.session.snapshots[version]
    says = call.turn("What is that?", [SayPrice(item)])
    assert _kinds(says) == [kind]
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
    ("plain", "then"),
    [
        # A reply that asks nothing is followed by the next question (6.3).
        ("A 2019 Tahoe, got it.", [(SpeechKind.ASK_VEHICLE, ASK_VEHICLE)]),
        ("You have 2 vehicles and 3 add-ons, right?", []),
        ("That is 100 percent hand done.", [(SpeechKind.ASK_VEHICLE, ASK_VEHICLE)]),
        ("The buckle and the accent trim are included.", [(SpeechKind.ASK_VEHICLE, ASK_VEHICLE)]),
    ],
)
def test_backstop_passes_plain_numbers_and_lookalikes(call, plain, then):
    says = call.turn("x", [], plain)
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.MODEL_REPLY, plain), *then]
    assert ModelReply(1, plain) in call.session.view


def test_two_held_back_sentences_and_one_plain_speak_the_neutral_line_once(call):
    says = call.turn("x", [], "That is 50 dollars. I will note the SUV. Or 60 bucks with wax!")
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.MODEL_REPLY, "I will note the SUV."),
        (SpeechKind.NEUTRAL, NEUTRAL),
        (SpeechKind.ASK_VEHICLE, ASK_VEHICLE),
    ]
    assert call.session.view[-3:] == [
        ModelReply(1, "I will note the SUV."),
        FixedLineSpoken("neutral"),
        FixedLineSpoken("ask_vehicle"),
    ]
    everything = repr(call.session.view) + repr(call.sent)
    assert "50 dollars" not in everything and "60 bucks" not in everything


def test_a_full_stop_inside_a_number_does_not_split_the_sentence(call):
    says = call.turn("x", [], "It is 1.50 dollars. Okay.")
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.MODEL_REPLY, "Okay."),
        (SpeechKind.NEUTRAL, NEUTRAL),
        (SpeechKind.ASK_VEHICLE, ASK_VEHICLE),
    ]
    assert "1" not in "".join(s.text for s in says)


def test_a_reply_that_is_all_money_speaks_only_the_neutral_line(call):
    says = call.turn("x", [], "That would be 80 dollars.")
    # The neutral line replaces the reply; no reply text is spoken, so the
    # next question follows it (6.3).
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.NEUTRAL, NEUTRAL),
        (SpeechKind.ASK_VEHICLE, ASK_VEHICLE),
    ]
    assert not any(isinstance(e, ModelReply) for e in call.session.view)


@pytest.mark.parametrize("empty", [None, "", "   ", "\n\n"])
def test_an_empty_reply_speaks_no_reply_text(call, empty):
    says = call.turn("x", [], empty)
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.ASK_VEHICLE, ASK_VEHICLE)]
    assert call.session.view[-2:] == [CallerSpeech(1, "x"), FixedLineSpoken("ask_vehicle")]


def test_templates_and_fixed_lines_are_not_screened(call):
    says = call.turn("An SUV.", [SetVehicleClass("suv"), SayPrice("full")])
    assert _kinds(says) == [
        SpeechKind.CHANGE_ACKNOWLEDGED,
        SpeechKind.PRICE,
        SpeechKind.ASK_PACKAGE,
    ]
    assert is_money_shaped(says[1].text)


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


def test_order_reply_text_then_neutral_then_proposal_lines_then_the_next_question(call):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    says = call.turn(
        "Boats? And how much is pet hair, and the clay bar?",
        [SayPrice("pet_hair"), DeclineOffMenu(), SayPrice("clay_wax")],
        "Sure thing. That is 40 dollars.",
    )
    assert _kinds(says) == [
        SpeechKind.MODEL_REPLY,
        SpeechKind.NEUTRAL,
        SpeechKind.PRICE,
        SpeechKind.OFF_MENU,
        SpeechKind.PRICE,
        SpeechKind.ASK_PACKAGE,
    ]
    assert says[0].text == "Sure thing."
    assert "Pet hair" in says[2].text and "Clay bar" in says[4].text


def test_order_proposal_lines_then_the_add_on_question_in_the_read_backs_place(call):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    says = call.turn(
        "Full detail. Boats? And how much is pet hair?",
        [SayPrice("pet_hair"), DeclineOffMenu(), SetPackage("full"), SayPrice("clay_wax")],
        "Sure thing. That is 40 dollars.",
    )
    # The quote is complete for the first time: the price line is sent
    # after all of the response's speech, in the read-back's place. The
    # change completed the quote, so the reply text is not spoken, and
    # nothing is held back from it (6.3). An add-on priced in the response
    # that completes the quote settles nothing (6.2 rule 2).
    assert _kinds(says) == [
        SpeechKind.PRICE,
        SpeechKind.OFF_MENU_CHANGED,
        SpeechKind.PRICE,
        SpeechKind.PRICE_LINE,
    ]
    assert call.session.state is State.COLLECTING
    assert call.session.add_on_offer is AddOnOffer.OPEN


def test_order_reply_text_then_proposal_lines_then_the_read_back(call):
    _to_the_add_on_question(call)
    says = call.turn(
        "No. Do you do boats? What's the exterior detail?",
        [DeclineOffMenu(), SayPrice("exterior")],
        "Okay.",
    )
    assert _kinds(says) == [
        SpeechKind.MODEL_REPLY,
        SpeechKind.OFF_MENU,
        SpeechKind.PRICE,
        SpeechKind.READ_BACK,
    ]
    assert call.session.state is State.READ_BACK


def test_order_lines_from_proposals_then_the_next_question(call):
    """No reply text is spoken (the backstop held it all), so the next question
    comes after the neutral line and every line the proposals produced."""
    call.turn("A truck.", [SetVehicleClass("truck")])
    says = call.turn(
        "Boats? Pet hair?",
        [DeclineOffMenu(), SayPrice("pet_hair")],
        "That is 40 dollars.",
    )
    assert _kinds(says) == [
        SpeechKind.NEUTRAL,
        SpeechKind.OFF_MENU,
        SpeechKind.PRICE,
        SpeechKind.ASK_PACKAGE,
    ]


# --- (g) the proposal recorded in its outcome ----------------------------------------


def _recorded(call):
    return [e.proposal for e in call.session.view if isinstance(e, ProposalOutcome)]


def test_each_proposal_is_recorded_with_its_name_and_argument(call):
    call.turn("An SUV, full detail.", [SetVehicleClass("suv"), SetPackage("full")])
    version = call.session.version
    call.turn(
        "Add pet hair, then take it off. What does clay bar cost? Yes.",
        [AddAddOn("pet_hair"), RemoveAddOn("pet_hair"), SayPrice("clay_wax"), Confirm(version)],
    )
    call.turn("Do you do boats?", [DeclineOffMenu()])
    call.turn("Get me a person.", [RequestHandoff("caller_asked")])
    call.turn("4 detail.", [DidYouMean("full")])
    assert _recorded(call) == [
        RecordedProposal(N.SET_VEHICLE_CLASS, "suv"),
        RecordedProposal(N.SET_PACKAGE, "full"),
        RecordedProposal(N.ADD_ADD_ON, "pet_hair"),
        RecordedProposal(N.REMOVE_ADD_ON, "pet_hair"),
        RecordedProposal(N.SAY_PRICE, "clay_wax"),
        RecordedProposal(N.CONFIRM, version),
        RecordedProposal(N.DECLINE_OFF_MENU, None),
        RecordedProposal(N.REQUEST_HANDOFF, "caller_asked"),
        RecordedProposal(N.DID_YOU_MEAN, "full"),
    ]
    # Every name the session handles was recorded once here.
    assert {r.name for r in _recorded(call)} == set(N)


@pytest.mark.parametrize("reason", sorted(MODEL_HANDOFF_REASONS))
def test_each_model_hand_off_reason_is_recorded(call, reason):
    call.turn("I give up.", [RequestHandoff(reason)])
    assert _recorded(call) == [RecordedProposal(N.REQUEST_HANDOFF, reason)]


class Text(str):
    """A str subclass: equal to a menu id, but able to carry anything else."""


OUTSIDE_ID = [
    "boat",
    "$140",
    "one hundred forty dollars",
    "",
    "SUV",
    3,
    None,
    True,
    ["suv"],
    Text("suv"),
    Text("full"),
]


@pytest.mark.parametrize("proposal", [SetVehicleClass, SetPackage, AddAddOn, RemoveAddOn, SayPrice])
@pytest.mark.parametrize("value", OUTSIDE_ID, ids=repr)
def test_an_id_outside_the_menu_is_recorded_as_absent(call, proposal, value):
    call.turn("Hmm.", [proposal(value)])
    [recorded] = _recorded(call)
    assert recorded.name is not None and recorded.argument is None
    assert _outcomes(call)[-1].accepted is False


def test_a_menu_id_of_another_kind_is_recorded_and_still_rejected(call):
    """6.3 records any menu id; whether it fits the proposal is the session's
    rejection, not the record's."""
    call.turn("Hmm.", [SetPackage("suv"), SayPrice("sedan"), AddAddOn("full")])
    assert _recorded(call) == [
        RecordedProposal(N.SET_PACKAGE, "suv"),
        RecordedProposal(N.SAY_PRICE, "sedan"),
        RecordedProposal(N.ADD_ADD_ON, "full"),
    ]
    outcomes = [e for e in call.session.view if isinstance(e, ProposalOutcome)]
    assert [e.accepted for e in outcomes] == [False, False, False]


def test_a_version_is_recorded_only_as_one_the_quote_has_had(call):
    """The closed set is 0 up to the version current when the proposal is
    applied, so a confirm after changes in the same response may name them."""
    call.turn(
        "An SUV, full detail, yes.",
        [
            Confirm(1),
            SetVehicleClass("suv"),
            Confirm(1),
            SetPackage("full"),
            Confirm(2),
            Confirm(3),
        ],
    )
    assert [r.argument for r in _recorded(call) if r.name is N.CONFIRM] == [None, 1, 2, None]


@pytest.mark.parametrize("version", [-1, "0", 0.0, True, False, None, [0], "zero"], ids=repr)
def test_a_version_of_the_wrong_type_or_range_is_recorded_as_absent(call, version):
    call.turn("Yes.", [Confirm(version)])
    assert _recorded(call) == [RecordedProposal(N.CONFIRM, None)]


def test_version_zero_is_recorded_before_any_change(call):
    call.turn("Yes.", [Confirm(0)])
    assert _recorded(call) == [RecordedProposal(N.CONFIRM, 0)]


@pytest.mark.parametrize(
    "reason",
    [
        "agent_unavailable",
        "read_back_failed",
        "caller asked",
        "CALLER_ASKED",
        "",
        1,
        None,
        True,
        Text("caller_asked"),
    ],
    ids=repr,
)
def test_a_hand_off_reason_outside_the_model_enum_is_recorded_as_absent(call, reason):
    call.turn("Hmm.", [RequestHandoff(reason)])
    assert _recorded(call) == [RecordedProposal(N.REQUEST_HANDOFF, None)]


@pytest.mark.parametrize(
    "proposal",
    [object(), "set_package", {"name": "set_package", "id": "full"}, None, 3],
    ids=["object", "a-name-as-text", "a-dict", "none", "an-int"],
)
def test_a_proposal_that_is_not_one_the_session_handles_has_no_name(call, proposal):
    call.turn("Hmm.", [proposal, SetVehicleClass("suv")])
    assert _recorded(call) == [
        RecordedProposal(None, None),
        RecordedProposal(N.SET_VEHICLE_CLASS, "suv"),
    ]


def test_a_proposal_after_the_hand_off_began_is_still_recorded(call):
    call.turn("I give up. An SUV.", [RequestHandoff("cannot_understand"), SetVehicleClass("suv")])
    assert _recorded(call) == [
        RecordedProposal(N.REQUEST_HANDOFF, "cannot_understand"),
        RecordedProposal(N.SET_VEHICLE_CLASS, "suv"),
    ]
    outcomes = [e for e in call.session.view if isinstance(e, ProposalOutcome)]
    assert outcomes[-1].reason is Reason.HANDING_OFF
    # The closing line is the last thing recorded (6.6).
    assert call.session.view[-1] == FixedLineSpoken("cannot_help")


# --- (i) notes ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reply", "left"),
    [
        ("(The agent looks up the price.)", ""),
        ("Got it. (The agent notes the SUV.) Which package?", "Got it. Which package?"),
        ("Sure (a (b) c) thing.", "Sure thing."),
        ("Sure (note).", "Sure."),
        ("Sure\t\n(note) thing.", "Sure thing."),
        ("Okay. (The agent will", "Okay."),
        ("Okay.(", "Okay."),
        ("Option a) is fine.", "Option a) is fine."),
        ("Option a) is fine (b).", "Option a) is fine."),
        ("(a)) stays", ") stays"),
        ("[a] {b} <c> stay.", "[a] {b} <c> stay."),
        ("No notes here.", "No notes here."),
        ("", ""),
    ],
)
def test_notes_are_every_span_in_parentheses(reply, left):
    assert remove_notes(reply) == left


def test_a_reply_that_is_only_a_note_speaks_only_its_proposals_lines(call):
    _with_an_suv(call)
    call.turn("Hello?", [], "Got it.")
    # The first recorded model run's reply that was only a note, with its proposal
    # (contract section 12 item 5 (i)).
    says = call.turn(
        "How much is clay bar and wax?",
        [SayPrice("clay_wax")],
        "(The agent looks up the clay bar and wax price for the caller.)",
    )
    assert _kinds(says) == [SpeechKind.PRICE, SpeechKind.ASK_PACKAGE]
    assert [e for e in call.session.view if isinstance(e, ModelReply)] == [ModelReply(2, "Got it.")]
    assert "looks up" not in repr(call.session.view) + repr(call.sent)
    assert FixedLineSpoken("neutral") not in call.session.view


def test_a_note_between_two_sentences_is_removed_and_both_are_spoken(call):
    says = call.turn("x", [], "Got it. (The agent notes the request.) Anything else?")
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.MODEL_REPLY, "Got it. Anything else?")]
    assert call.session.view[-1] == ModelReply(1, "Got it. Anything else?")


def test_money_inside_a_note_causes_no_neutral_line(call):
    says = call.turn("x", [], "Okay. (The price is 50 dollars, 1.50 a foot.)")
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.MODEL_REPLY, "Okay."),
        (SpeechKind.ASK_VEHICLE, ASK_VEHICLE),
    ]
    assert "50" not in repr(call.session.view)


def test_a_money_sentence_outside_a_note_is_still_held_back(call):
    says = call.turn("x", [], "(A note.) That is 50 dollars. Okay.")
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.MODEL_REPLY, "Okay."),
        (SpeechKind.NEUTRAL, NEUTRAL),
        (SpeechKind.ASK_VEHICLE, ASK_VEHICLE),
    ]


# --- (j) the off-menu decline ------------------------------------------------------------

DECLINE_REPLY = "Sorry, we don't do boats. That would be 50 dollars anyway."


def test_a_decline_only_response_speaks_the_off_menu_line_and_not_its_reply(call):
    _to_read_back_state(call)
    says = call.turn("Do you do boats?", [DeclineOffMenu()], DECLINE_REPLY)
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.OFF_MENU, OFF_MENU)]
    assert not any(isinstance(e, ModelReply) for e in call.session.view)
    assert FixedLineSpoken("neutral") not in call.session.view


def test_a_rejected_proposal_beside_the_decline_does_not_keep_the_reply(call):
    _to_read_back_state(call)
    says = call.turn(
        "Boats, or a boat package?", [SetPackage("boat"), DeclineOffMenu()], DECLINE_REPLY
    )
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.OFF_MENU, OFF_MENU)]
    assert not any(isinstance(e, ModelReply) for e in call.session.view)


def test_two_declines_are_still_a_decline_only_response(call):
    _to_read_back_state(call)
    says = call.turn("Boats? Planes?", [DeclineOffMenu(), DeclineOffMenu()], DECLINE_REPLY)
    assert _kinds(says) == [SpeechKind.OFF_MENU, SpeechKind.OFF_MENU]


def test_a_decline_beside_an_accepted_price_answer_keeps_the_reply(call):
    says = call.turn("Pet hair? Boats?", [SayPrice("pet_hair"), DeclineOffMenu()], DECLINE_REPLY)
    # The reply is spoken under notes and the backstop, so it may decline twice.
    # say_price with no vehicle asks for it, so the next question is not asked again.
    assert _kinds(says) == [
        SpeechKind.MODEL_REPLY,
        SpeechKind.NEUTRAL,
        SpeechKind.ASK_VEHICLE,
        SpeechKind.OFF_MENU,
    ]
    assert says[0].text == "Sorry, we don't do boats."
    assert ModelReply(1, "Sorry, we don't do boats.") in call.session.view


@pytest.mark.parametrize(
    "proposals",
    [[SetVehicleClass("suv"), DeclineOffMenu()], [DeclineOffMenu(), SetVehicleClass("suv")]],
    ids=["change-first", "decline-first"],
)
def test_a_decline_beside_a_change_speaks_the_acknowledgement_and_no_reply(call, menu, proposals):
    """Items 5 (j) and 25 (a) as item 28 (e) replaces them."""
    says = call.turn("An SUV. Boats?", proposals, DECLINE_REPLY)
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.CHANGE_ACKNOWLEDGED, GOT_SUV),
        (SpeechKind.OFF_MENU_CHANGED, OFF_MENU_CHANGED),
        (
            SpeechKind.ASK_PACKAGE,
            package_question(menu.package_question, [item.label for item in menu.packages]),
        ),
    ]
    assert not any(isinstance(e, ModelReply) for e in call.session.view)
    assert FixedLineSpoken("neutral") not in call.session.view


# --- (k) the next question ---------------------------------------------------------------


def test_the_package_question_names_each_package_in_menu_order(menu):
    # With no words of the menu's own (revision 34 added those).
    text = package_question(None, [item.label for item in menu.packages])
    assert text == (
        "Which package would you like: exterior detail, interior detail, or full detail?"
    )
    assert not is_money_shaped(text) and not any(ch.isdigit() for ch in text)


@pytest.mark.parametrize(
    ("labels", "text"),
    [
        (["full detail"], "Which package would you like: full detail?"),
        (["wash", "wax"], "Which package would you like: wash or wax?"),
        (["a", "b", "c", "d"], "Which package would you like: a, b, c, or d?"),
    ],
)
def test_the_package_question_joins_any_number_of_labels(labels, text):
    assert package_question(None, labels) == text


def test_no_vehicle_and_no_reply_asks_for_the_vehicle(call):
    says = call.turn("Hi, I need a quote.", [])
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.ASK_VEHICLE, ASK_VEHICLE)]
    assert call.session.view[-1] == FixedLineSpoken("ask_vehicle")


def test_the_vehicle_question_is_asked_once_when_say_price_already_asked(call):
    says = call.turn("How much is pet hair?", [SayPrice("pet_hair")])
    assert _kinds(says) == [SpeechKind.ASK_VEHICLE]


def test_a_vehicle_and_no_package_asks_the_package_question(call, menu):
    says = call.turn("An SUV.", [SetVehicleClass("suv")])
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.CHANGE_ACKNOWLEDGED, GOT_SUV),
        (
            SpeechKind.ASK_PACKAGE,
            package_question(menu.package_question, [item.label for item in menu.packages]),
        ),
    ]
    assert call.session.view[-1] == FixedLineSpoken("ask_package")


def test_a_complete_quote_gets_the_price_line_the_add_on_question_then_its_read_back(call):
    says = call.turn("An SUV, full detail.", [SetVehicleClass("suv"), SetPackage("full")])
    assert _kinds(says) == [SpeechKind.PRICE_LINE]
    says = call.turn("Sounds good.", [])
    assert _kinds(says) == [SpeechKind.ASK_ADD_ONS]
    says = call.turn("No, that's all.", [])
    assert _kinds(says) == [SpeechKind.READ_BACK]


@pytest.mark.parametrize(
    "reply",
    [
        "Got it. Which package?",
        "Which package? I can help with any of them.",
        'Got it, "which package?"',
        "Got it, 'which package?'",
        "Got it, \u201cwhich package?\u201d",
        "Got it, \u2018which package?\u2019",
        "Got it, \u00abwhich package?\u00bb",
        # Two closing marks after the question mark.
        'Got it, \u201cwhich package?\u2019"',
        "Got it.\nWhich package?",
    ],
    ids=[
        "last",
        "first",
        "straight-double",
        "straight-single",
        "curly-double",
        "curly-single",
        "guillemet",
        "two-closing",
        "line",
    ],
)
def test_spoken_reply_text_that_asks_means_no_next_question(call, reply):
    _with_an_suv(call)
    says = call.turn("Hm.", [], reply)
    assert _kinds(says) == [SpeechKind.MODEL_REPLY]
    assert isinstance(call.session.view[-1], ModelReply)


@pytest.mark.parametrize(
    "reply",
    [
        # The second recorded run's price reply that asks nothing.
        "I'll look up that price for you.",
        "Great!",
        "Got it, the SUV",
        # A question mark that is not the last mark of its sentence.
        'You said "which one?" earlier.',
        "Really?!",
        "Which package?)",
        # An opening quotation mark after it is not a closing one.
        "Which package?\u201c",
    ],
    ids=[
        "full-stop",
        "exclamation",
        "no-mark",
        "inside",
        "then-exclamation",
        "paren",
        "opening-quote",
    ],
)
def test_spoken_reply_text_that_asks_nothing_gets_the_next_question(call, menu, reply):
    _with_an_suv(call)
    says = call.turn("Hm.", [], reply)
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.MODEL_REPLY, reply),
        (
            SpeechKind.ASK_PACKAGE,
            package_question(menu.package_question, [item.label for item in menu.packages]),
        ),
    ]
    assert call.session.view[-2:] == [ModelReply(2, reply), FixedLineSpoken("ask_package")]


def test_a_question_only_inside_a_note_does_not_count(call):
    says = call.turn("x", [], "Sure (want more?) okay.")
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.MODEL_REPLY, "Sure okay."),
        (SpeechKind.ASK_VEHICLE, ASK_VEHICLE),
    ]


@pytest.mark.parametrize(
    ("reply", "spoken"),
    [
        # Left in, the note would split into sentences that end with "?".
        ("Got it (which package? the full one?) sure.", "Got it sure."),
        # Left in, the unclosed note would end the reply with "?".
        ("Okay, an SUV (which package?", "Okay, an SUV"),
    ],
    ids=["note-with-sentences", "unclosed-note"],
)
def test_a_note_is_removed_before_the_question_mark_is_read(call, menu, reply, spoken):
    _with_an_suv(call)
    says = call.turn("Hm.", [], reply)
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.MODEL_REPLY, spoken),
        (
            SpeechKind.ASK_PACKAGE,
            package_question(menu.package_question, [item.label for item in menu.packages]),
        ),
    ]


def test_a_money_shaped_question_does_not_count(call):
    says = call.turn("x", [], "Is fifty dollars okay?")
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.NEUTRAL, NEUTRAL),
        (SpeechKind.ASK_VEHICLE, ASK_VEHICLE),
    ]


def test_a_held_back_question_beside_a_spoken_statement_does_not_count(call):
    says = call.turn("x", [], "Got it. Is that 50 dollars?")
    assert _kinds(says) == [SpeechKind.MODEL_REPLY, SpeechKind.NEUTRAL, SpeechKind.ASK_VEHICLE]
    assert says[0].text == "Got it."


@pytest.mark.parametrize(
    ("reply", "asks"),
    [
        ("", False),
        ("(Which one?)", False),
        ("Is it 50 dollars?", False),
        ("Okay. Which one?", True),
        ("Which one? Okay.", True),
        ("Okay.", False),
    ],
)
def test_the_screened_reply_asks_only_through_a_spoken_sentence(reply, asks):
    screened = screen_reply(reply)
    assert screened.asks is asks
    assert screened.text or not screened.asks


def test_in_read_back_reply_text_that_asks_nothing_gets_no_next_question(call):
    _to_read_back_state(call)
    says = call.turn("Hmm.", [], "Okay.")
    assert _kinds(says) == [SpeechKind.MODEL_REPLY]
    assert call.session.state is State.READ_BACK


def test_in_read_back_a_response_with_nothing_to_say_gets_the_confirm_question(call):
    # Item 31 (d2), which replaces item 5 (k)'s last sentence: until revision
    # 32 these responses spoke nothing.
    version = _to_read_back_state(call)
    for proposals, reply in (
        ([Confirm(version + 5)], None),
        ([], "(The agent waits.)"),
        ([], None),
    ):
        assert _kinds(call.turn("Hmm.", proposals, reply)) == [SpeechKind.CONFIRM_QUESTION]
        assert call.session.state is State.READ_BACK
        assert call.session.state_version == version
    assert call.session.snapshots == {}


def test_in_confirmed_there_is_no_next_question(call):
    version = _to_read_back_state(call)
    call.turn("Yes.", [Confirm(version)])
    assert call.session.state is State.CONFIRMED
    # Item 31 (d2): no next question, and no silence: the all-set line.
    assert _kinds(call.turn("Thanks.", [])) == [SpeechKind.ALL_SET]


def test_a_hand_off_asks_no_next_question(call):
    says = call.turn("I give up.", [RequestHandoff("cannot_understand")])
    assert _kinds(says) == [SpeechKind.CANNOT_HELP]
    assert call.session.state is State.HANDOFF


# --- item 22 (c): sentences that name the caller ---------------------------------------

DROP_ALL = "The caller wants to drop all three add-ons and keep the full detail."
REMOVE_ALL = [RemoveAddOn("pet_hair"), RemoveAddOn("engine_bay"), RemoveAddOn("odor_treatment")]


def _read_back_with_three_add_ons(call):
    """The drop_all_add_ons situation of the recorded runs: an SUV, the full
    detail and three add-ons, read back after the price line and the add-on
    question."""
    says = call.turn(
        "An SUV, full detail, with pet hair removal, engine bay cleaning and odor treatment.",
        [
            SetVehicleClass("suv"),
            SetPackage("full"),
            AddAddOn("pet_hair"),
            AddAddOn("engine_bay"),
            AddAddOn("odor_treatment"),
        ],
    )
    assert _kinds(says) == [SpeechKind.PRICE_LINE]
    assert _kinds(call.turn("Okay.", [])) == [SpeechKind.ASK_ADD_ONS]
    assert _kinds(call.turn("No, that's all.", [])) == [SpeechKind.READ_BACK]


def _texts_heard_and_viewed(call):
    replies = [e.text for e in call.session.view if isinstance(e, ModelReply)]
    return [s.text for s in call.sent] + replies


WANTS_SUV = "The caller wants an SUV."


def test_a_sentence_naming_the_caller_is_removed_and_the_rest_is_spoken(call):
    # The response changes nothing, so its reply text is spoken (item 28 (e)).
    _with_an_suv(call)
    says = call.turn("An SUV, I said.", [], f"{WANTS_SUV} I'll set that now.")
    assert _kinds(says) == [SpeechKind.MODEL_REPLY, SpeechKind.ASK_PACKAGE]
    assert says[0].text == "I'll set that now."
    assert ModelReply(call.session.turn, "I'll set that now.") in call.session.view
    assert FixedLineSpoken("neutral") not in call.session.view
    assert not any("caller" in text.lower() for text in _texts_heard_and_viewed(call))


def test_a_reply_that_only_names_the_caller_speaks_no_reply_text(call):
    _with_an_suv(call)
    says = call.turn("An SUV, I said.", [], WANTS_SUV)
    assert _kinds(says) == [SpeechKind.ASK_PACKAGE]
    assert not [e for e in call.session.view if isinstance(e, ModelReply)]
    assert FixedLineSpoken("neutral") not in call.session.view


@pytest.mark.parametrize(
    "sentence",
    [
        "Callers often choose the full detail.",
        "THE CALLER'S quote is ready.",
        "The caller\u2019s quote is ready.",
        "I'll tell the caller.",
        "Got it, caller?",
    ],
)
def test_a_sentence_holding_the_whole_word_in_any_case_is_removed(call, sentence):
    says = call.turn("x", [], sentence)
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.ASK_VEHICLE, ASK_VEHICLE)]
    assert sentence not in _texts_heard_and_viewed(call)
    assert FixedLineSpoken("neutral") not in call.session.view


@pytest.mark.parametrize(
    "sentence", ["Thanks for calling.", "I'll recall that.", "You called at a good time."]
)
def test_a_sentence_with_only_a_longer_word_is_spoken(call, sentence):
    says = call.turn("x", [], sentence)
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.MODEL_REPLY, sentence),
        (SpeechKind.ASK_VEHICLE, ASK_VEHICLE),
    ]


@pytest.mark.parametrize(
    ("sentence", "names"),
    [
        ("The caller wants wax.", True),
        ("CALLERS", True),
        ("the caller's", True),
        ("caller", True),
        ("Thanks for calling.", False),
        ("It was called the full detail.", False),
        ("I'll recall that.", False),
        ("Call me Al.", False),
        # The letters inside a longer token are not the whole word.
        ("The telecallers rang.", False),
        ("Check the callerid.", False),
        ("", False),
    ],
)
def test_names_the_caller_is_the_whole_word_in_any_case(sentence, names):
    assert names_the_caller(sentence) is names


def test_a_removed_question_does_not_count_as_asking(call, menu):
    _with_an_suv(call)
    says = call.turn("Hm.", [], "Does the caller want wax?")
    assert [(s.kind, s.text) for s in says] == [
        (
            SpeechKind.ASK_PACKAGE,
            package_question(menu.package_question, [item.label for item in menu.packages]),
        ),
    ]


def test_a_spoken_question_beside_a_removed_sentence_still_asks(call):
    _with_an_suv(call)
    says = call.turn("Hm.", [], "The caller has an SUV. Which package?")
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.MODEL_REPLY, "Which package?")]


def test_a_money_sentence_naming_the_caller_is_held_back_with_the_neutral_line_once(call):
    says = call.turn("x", [], "The caller said fifty dollars.")
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.NEUTRAL, NEUTRAL),
        (SpeechKind.ASK_VEHICLE, ASK_VEHICLE),
    ]
    says = call.turn("x", [], "The caller said fifty dollars. The caller wants wax. Okay.")
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.MODEL_REPLY, "Okay."),
        (SpeechKind.NEUTRAL, NEUTRAL),
        (SpeechKind.ASK_VEHICLE, ASK_VEHICLE),
    ]


def test_the_word_inside_a_note_goes_with_the_note(call):
    says = call.turn("x", [], "Sure. (The caller wants wax.)")
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.MODEL_REPLY, "Sure."),
        (SpeechKind.ASK_VEHICLE, ASK_VEHICLE),
    ]


@pytest.mark.parametrize(
    ("reply", "text", "held_back", "asks"),
    [
        (f"{DROP_ALL} I'll remove them now.", "I'll remove them now.", False, False),
        (DROP_ALL, "", False, False),
        ("Does the caller want wax?", "", False, False),
        ("The caller said fifty dollars.", "", True, False),
        ("The caller has an SUV. Which package?", "Which package?", False, True),
    ],
)
def test_the_screened_reply_for_a_sentence_naming_the_caller(reply, text, held_back, asks):
    assert screen_reply(reply) == ScreenedReply(text, held_back, asks)


# --- item 24 (c): reply text after a change that leaves the quote complete --------------

NARRATED = (
    "The caller wants to drop all three add-ons, leaving the SUV and full detail. "
    "I'll remove them, and the quote will then be read back for them."
)


def _replies_viewed(call):
    return [e.text for e in call.session.view if isinstance(e, ModelReply)]


def _only_the_read_back(call, says, reply):
    assert _kinds(says) == [SpeechKind.READ_BACK]
    assert reply not in _texts_heard_and_viewed(call)
    assert FixedLineSpoken("neutral") not in call.session.view


def _to_the_price_line(call):
    says = call.turn("An SUV, full detail.", [SetVehicleClass("suv"), SetPackage("full")])
    assert _kinds(says) == [SpeechKind.PRICE_LINE]
    assert call.session.price_line is PriceLine.ASKED


def _to_the_add_on_question(call):
    _to_the_price_line(call)
    says = call.turn("Sounds good.", [])
    assert _kinds(says) == [SpeechKind.ASK_ADD_ONS]
    assert call.session.add_on_offer is AddOnOffer.ASKED


def test_a_reply_that_narrates_a_change_before_the_read_back_is_not_spoken(call):
    _read_back_with_three_add_ons(call)
    version = call.session.version
    says = call.turn("Never mind the add-ons.", REMOVE_ALL, NARRATED)
    _only_the_read_back(call, says, NARRATED)
    assert call.session.version > version
    assert _replies_viewed(call) == []
    assert not any("read back" in text for text in _texts_heard_and_viewed(call))


def test_an_acknowledged_change_before_the_read_back_speaks_only_the_read_back(call):
    _read_back_with_three_add_ons(call)
    reply = "I've switched you to the exterior detail."
    _only_the_read_back(
        call, call.turn("Exterior instead.", [SetPackage("exterior")], reply), reply
    )
    assert _replies_viewed(call) == []


def test_a_money_reply_before_the_read_back_brings_no_neutral_line(call):
    _read_back_with_three_add_ons(call)
    reply = "That's fifty dollars less."
    says = call.turn("Drop the pet hair.", [RemoveAddOn("pet_hair")], reply)
    _only_the_read_back(call, says, reply)
    assert NEUTRAL not in [s.text for s in call.sent]


def test_a_price_answer_beside_a_change_is_spoken_before_the_read_back(call):
    _read_back_with_three_add_ons(call)
    reply = "Sure, I've taken that off."
    says = call.turn(
        "Drop the pet hair. What was it again?",
        [RemoveAddOn("pet_hair"), SayPrice("pet_hair")],
        reply,
    )
    assert _kinds(says) == [SpeechKind.PRICE, SpeechKind.READ_BACK]
    assert reply not in _texts_heard_and_viewed(call)


def test_a_decline_beside_a_change_is_spoken_before_the_read_back(call):
    _read_back_with_three_add_ons(call)
    reply = "I've taken that off, and we don't do boats."
    says = call.turn(
        "Drop the pet hair. Do you do boats?", [RemoveAddOn("pet_hair"), DeclineOffMenu()], reply
    )
    assert _kinds(says) == [SpeechKind.OFF_MENU_CHANGED, SpeechKind.READ_BACK]
    assert reply not in _texts_heard_and_viewed(call)


def test_an_add_on_added_in_answer_to_the_question_speaks_only_the_read_back(call):
    _to_the_add_on_question(call)
    reply = "Sure, I've added pet hair removal."
    # 6.3: they hear its price first, and the reply that says it was added is dropped.
    says = call.turn("Pet hair.", [AddAddOn("pet_hair")], reply)
    assert _kinds(says) == [SpeechKind.ADD_ON_PRICE_LINE]
    assert reply not in _texts_heard_and_viewed(call)
    assert call.session.add_on_offer is AddOnOffer.SETTLED
    _only_the_read_back(call, call.turn("Yes.", [AddAddOn("pet_hair")], reply), reply)


@pytest.mark.parametrize(
    ("proposals", "reply", "accepted"),
    [
        ([], "No problem, no add-ons then.", []),
        ([RemoveAddOn("pet_hair")], "Sure, I'll take that off.", [True]),
        ([RemoveAddOn("tinting")], "Sure, I'll take that off.", [False]),
    ],
    ids=["no-proposal", "accepted-no-op", "rejected"],
)
def test_a_reply_with_no_change_before_the_read_back_is_spoken(call, proposals, reply, accepted):
    _to_the_add_on_question(call)
    version = call.session.version
    says = call.turn("No thanks.", proposals, reply)
    assert [(s.kind, s.text) for s in says[:1]] == [(SpeechKind.MODEL_REPLY, reply)]
    assert _kinds(says) == [SpeechKind.MODEL_REPLY, SpeechKind.READ_BACK]
    assert call.session.version == version
    assert [o.accepted for o in _outcomes(call) if o.turn == call.session.turn] == accepted
    assert _replies_viewed(call) == [reply]


# Sequence 94 of the eighth run, word for word (item 24 (a)).
NARRATED_BEFORE_THE_QUESTION = (
    "The quote now has a vehicle class and a package, so the add-on question will be "
    "asked for me. I'll record the package and the pet hair removal now."
)


def test_a_reply_that_narrates_a_change_before_the_price_line_is_not_spoken(call):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    says = call.turn(
        "The full package. I have a dog, so pet hair removal too.",
        [SetPackage("full"), AddAddOn("pet_hair")],
        NARRATED_BEFORE_THE_QUESTION,
    )
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.PRICE_LINE, PRICE_SUV_FULL_PET_HAIR)]
    # 26 (e): the price line names pet hair removal, and the list of add-ons
    # offered after it does not.
    (question,) = call.turn("Okay.", [])
    assert question.text == EXTRAS_TWO
    assert _replies_viewed(call) == []
    assert NARRATED_BEFORE_THE_QUESTION not in _texts_heard_and_viewed(call)
    assert not any("asked for me" in text for text in _texts_heard_and_viewed(call))
    assert FixedLineSpoken("neutral") not in call.session.view


def test_an_acknowledged_package_before_the_price_line_speaks_only_the_price_line(call):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    reply = "Sure, the full detail."
    says = call.turn("Full.", [SetPackage("full")], reply)
    assert _kinds(says) == [SpeechKind.PRICE_LINE]
    assert reply not in _texts_heard_and_viewed(call)
    assert _replies_viewed(call) == []


def test_a_price_answer_with_no_change_keeps_its_reply(call):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    reply = "That's on the menu."
    says = call.turn("How much is the full detail?", [SayPrice("full")], reply)
    assert [(s.kind, s.text) for s in says[:1]] == [(SpeechKind.MODEL_REPLY, reply)]
    assert _kinds(says) == [SpeechKind.MODEL_REPLY, SpeechKind.PRICE, SpeechKind.ASK_PACKAGE]
    assert _replies_viewed(call) == [reply]


def test_a_reply_beside_a_change_to_an_incomplete_quote_is_not_spoken(call):
    """Items 23 (c) and 24 (c) as item 28 (e) replaces them."""
    reply = "Got it, an SUV. Which package would you like?"
    says = call.turn("An SUV.", [SetVehicleClass("suv")], reply)
    assert [(s.kind, s.text) for s in says] == [
        (SpeechKind.CHANGE_ACKNOWLEDGED, GOT_SUV),
        (
            SpeechKind.ASK_PACKAGE,
            package_question(call.menu.package_question, [i.label for i in call.menu.packages]),
        ),
    ]
    assert _replies_viewed(call) == []
    assert not any(reply in text for text in _texts_heard_and_viewed(call))


def test_on_a_menu_with_no_add_ons_each_change_is_acknowledged_by_the_session(raw_menu):
    call = Call(parse_menu(json.dumps(_no_add_ons(raw_menu))))
    says = call.turn("An SUV.", [SetVehicleClass("suv")], "Got it, an SUV.")
    assert _kinds(says) == [SpeechKind.CHANGE_ACKNOWLEDGED, SpeechKind.ASK_PACKAGE]
    assert call.session.add_on_offer is AddOnOffer.OPEN
    reply = "Sure, the full detail."
    _only_the_read_back(call, call.turn("Full.", [SetPackage("full")], reply), reply)
    assert _replies_viewed(call) == []


# --- 6.2 rule 2, revision 33: the price line and the add-on question ---------------
# (evidence 32 (a) and (c); it takes the place of revision 28's acknowledgement)

# Hand-copied from 6.2 rule 2, "The price line" and "The add-on question",
# with the sample menu's amounts for an SUV.
PRICE_SUV_FULL = (
    "Got it. The full detail for your SUV is one hundred seventy dollars. How does that sound?"
)
PRICE_SUV_FULL_PET_HAIR = (
    "Got it. The full detail for your SUV is one hundred seventy dollars. "
    "Pet hair removal is forty dollars. That's two hundred ten dollars so far. "
    "How does that sound?"
)
PRICE_SUV_FULL_TWO = (
    "Got it. The full detail for your SUV is one hundred seventy dollars. "
    "Pet hair removal is forty dollars. Engine bay cleaning is thirty five dollars. "
    "That's two hundred forty five dollars so far. How does that sound?"
)
PRICE_SUV_EXTERIOR = (
    "Got it. The exterior detail for your SUV is seventy five dollars. How does that sound?"
)
EXTRAS_THREE = (
    "We also have a few extras that go with the full detail: pet hair removal, "
    "clay bar and wax, and odor treatment. Would you like to hear about any of those, "
    "or keep it at one hundred seventy dollars?"
)
EXTRAS_TWO = (
    "We also have a few extras that go with the full detail: clay bar and wax, and "
    "odor treatment. Would you like to hear about any of those, or keep it at "
    "two hundred ten dollars?"
)
EXTRAS_EXTERIOR = (
    "We also have a few extras that go with the exterior detail: clay bar and wax, "
    "headlight restoration, and engine bay cleaning. Would you like to hear about any "
    "of those, or keep it at seventy five dollars?"
)


def _no_add_ons(raw_menu):
    raw_menu["add_ons"] = []
    raw_menu["add_on_price_cents"] = {}
    raw_menu["add_on_offers"] = {package: [] for package in raw_menu["add_on_offers"]}
    return raw_menu


def _price_lines(call):
    return [s for s in call.sent if s.kind is SpeechKind.PRICE_LINE]


@pytest.mark.parametrize(
    "turns",
    [
        [[SetVehicleClass("suv")], [SetPackage("full")]],
        [[SetPackage("full")], [SetVehicleClass("suv")]],
    ],
    ids=["vehicle_then_package", "package_then_vehicle"],
)
def test_the_price_line_states_the_quote_whichever_change_completed_it(call, turns):
    # One stretch of speech: the line is read from the quote, so it is the
    # same whichever change completed it.
    call.turn("First.", turns[0])
    says = call.turn("Second.", turns[1])
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.PRICE_LINE, PRICE_SUV_FULL)]
    says = call.turn("Sounds good.", [])
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.ASK_ADD_ONS, EXTRAS_THREE)]


def test_the_sample_lines_of_the_contract_are_spoken_word_for_word(call):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    says = call.turn("Just the outside.", [SetPackage("exterior")])
    assert [s.text for s in says] == [PRICE_SUV_EXTERIOR]
    assert [s.text for s in call.turn("Okay.", [])] == [EXTRAS_EXTERIOR]


def test_an_add_on_held_is_priced_by_the_price_line_and_not_offered(call):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    says = call.turn("Full, with pet hair.", [SetPackage("full"), AddAddOn("pet_hair")])
    assert [s.text for s in says] == [PRICE_SUV_FULL_PET_HAIR]
    # Named before the selection was complete, it settled nothing: the add-on
    # question offers the rest.
    assert call.session.add_on_offer is AddOnOffer.OPEN
    assert [s.text for s in call.turn("Okay.", [])] == [EXTRAS_TWO]


def test_add_ons_held_are_priced_in_menu_order(call):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    says = call.turn(
        "Full, engine bay and pet hair.",
        [AddAddOn("engine_bay"), AddAddOn("pet_hair"), SetPackage("full")],
    )
    assert [s.text for s in says] == [PRICE_SUV_FULL_TWO]


def test_the_models_own_acknowledgement_is_not_spoken_beside_the_price_line(call):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    says = call.turn("Full.", [SetPackage("full")], "Great, the full detail.")
    assert [s.text for s in says] == [PRICE_SUV_FULL]
    assert "Great, the full detail." not in _texts_heard_and_viewed(call)


def test_a_read_back_in_the_price_lines_place_has_no_price_line(call, raw_menu):
    listed = [AddAddOn(item_id) for item_id in call.menu.add_on_offers["full"]]
    says = call.turn("Everything.", [SetVehicleClass("suv"), SetPackage("full"), *listed])
    assert _kinds(says) == [SpeechKind.READ_BACK]
    assert _price_lines(call) == []
    bare = Call(parse_menu(json.dumps(_no_add_ons(raw_menu))))
    says = bare.turn("An SUV, full.", [SetVehicleClass("suv"), SetPackage("full")])
    assert _kinds(says) == [SpeechKind.READ_BACK]
    assert _price_lines(bare) == []


def test_a_later_change_gets_its_read_back_and_no_second_price_line(call):
    _to_read_back_state(call)
    assert len(_price_lines(call)) == 1
    says = call.turn("Make it the exterior.", [SetPackage("exterior")])
    assert _kinds(says) == [SpeechKind.READ_BACK]
    assert len(_price_lines(call)) == 1
    assert len([s for s in call.sent if s.kind is SpeechKind.ASK_ADD_ONS]) == 1


@pytest.mark.parametrize(
    ("change", "line"),
    [
        # The package is not the one the last price line named (revision 34).
        (
            SetPackage("exterior"),
            "Sure, we can do the exterior detail. For your SUV, that's seventy five dollars. "
            "How does that sound?",
        ),
        (
            SetVehicleClass("sedan"),
            "Got it. The full detail for your sedan is one hundred forty dollars. "
            "How does that sound?",
        ),
    ],
    ids=["package", "vehicle-class"],
)
def test_a_change_of_what_is_priced_before_any_offer_gets_the_price_line_again(call, change, line):
    """6.2 rule 2: with the offer still open, a changed vehicle class or
    package puts the price line back to open, from asked."""
    _to_the_price_line(call)
    says = call.turn("Actually, change that.", [change])
    assert [(s.kind, s.text) for s in says] == [(SpeechKind.PRICE_LINE, line)]
    assert call.session.price_line is PriceLine.ASKED
    assert call.session.add_on_offer is AddOnOffer.OPEN
    assert _kinds(call.turn("Okay.", [])) == [SpeechKind.ASK_ADD_ONS]


def test_setting_what_the_quote_already_holds_does_not_repeat_the_price_line(call):
    _to_the_price_line(call)
    says = call.turn("The full detail, yes.", [SetPackage("full"), SetVehicleClass("suv")])
    assert _kinds(says) == [SpeechKind.ASK_ADD_ONS]
    assert len(_price_lines(call)) == 1


@pytest.mark.parametrize(
    "change",
    [SetPackage("exterior"), SetVehicleClass("sedan")],
    ids=["package", "vehicle-class"],
)
def test_once_the_offer_is_asked_a_change_gets_the_read_back_not_the_price_line(call, change):
    _to_the_add_on_question(call)
    says = call.turn("Actually, change that.", [change])
    assert _kinds(says) == [SpeechKind.READ_BACK]
    assert call.session.price_line is PriceLine.SETTLED
    assert call.session.add_on_offer is AddOnOffer.SETTLED
    assert len(_price_lines(call)) == 1


def test_an_add_on_asked_for_at_the_price_line_is_not_followed_by_the_add_on_question(call):
    """6.2 rule 2: with the selection complete before the response, an add,
    held back or accepted, settles the offer too. The read-back still lets
    them change."""
    _to_the_price_line(call)
    says = call.turn("Add the clay bar.", [AddAddOn("clay_wax")])
    assert _kinds(says) == [SpeechKind.ADD_ON_PRICE_LINE]
    assert call.session.add_on_offer is AddOnOffer.SETTLED
    assert _kinds(call.turn("Yes.", [AddAddOn("clay_wax")])) == [SpeechKind.READ_BACK]
    assert [s for s in call.sent if s.kind is SpeechKind.ASK_ADD_ONS] == []


def test_an_add_that_is_not_in_the_menu_at_the_price_line_settles_no_offer(call):
    """6.2 rule 2 names an add that is held back or accepted. One that is
    rejected shows no add-on they want, so the add-on question follows."""
    _to_the_price_line(call)
    says = call.turn("Add the ceramic coating.", [AddAddOn("ceramic")])
    outcomes = [e for e in call.session.view if isinstance(e, ProposalOutcome)]
    assert (outcomes[-1].accepted, outcomes[-1].reason) == (False, Reason.NOT_IN_MENU)
    assert _kinds(says) == [SpeechKind.ASK_ADD_ONS]
    assert call.session.add_on_offer is AddOnOffer.ASKED


def test_a_price_question_at_the_add_on_question_gets_the_add_on_price_line(call):
    _to_the_add_on_question(call)
    says = call.turn("How much is pet hair?", [SayPrice("pet_hair")])
    assert [(s.kind, s.text) for s in says] == [
        (
            SpeechKind.ADD_ON_PRICE_LINE,
            "Pet hair removal is extra time spent lifting dog or cat hair out of the seats "
            "and carpet. That's an additional forty dollars, which would bring your total "
            "to two hundred ten dollars. Would you like me to include that?",
        )
    ]
    assert len(_price_lines(call)) == 1


def test_every_amount_of_the_price_line_and_the_question_is_the_quotes(menu):
    """32 (a): every vehicle class, package and add-on subset of the sample
    menu. The lines hold the amounts `quote` gives for the selection, as
    `amount_words` says them, and no digit."""
    count = 0
    for vehicle in menu.vehicle_classes:
        for package in menu.packages:
            for size in range(len(menu.add_ons) + 1):
                for held in combinations(menu.add_ons, size):
                    ids = frozenset(a.id for a in held)
                    priced = quote(Selection(vehicle.id, package.id, ids), menu)
                    line = price_line(priced, vehicle.label)
                    for part in priced.lines:
                        assert f" is {amount_words(part.cents)}." in line
                    so_far = f"That's {amount_words(priced.total_cents)} so far."
                    assert (so_far in line) == bool(held)
                    assert line.count(" dollars") + line.count(" dollar ") >= len(priced.lines)
                    assert not any(ch.isdigit() for ch in line)
                    offered = [i for i in menu.add_on_offers[package.id] if i not in ids]
                    if offered:
                        question = add_on_question(
                            package.label, [menu.label(i) for i in offered], priced.total_cents
                        )
                        assert question.endswith(
                            f"or keep it at {amount_words(priced.total_cents)}?"
                        )
                        assert not any(ch.isdigit() for ch in question)
                    count += 1
    assert count == len(menu.vehicle_classes) * len(menu.packages) * 2 ** len(menu.add_ons)


def test_the_add_on_question_names_no_price_of_an_add_on(menu):
    """It states the total and nothing else: on a menu where every add-on
    price differs from every total, no add-on amount is in it."""
    for package in menu.packages:
        offered = menu.add_on_offers[package.id]
        priced = quote(Selection("suv", package.id, frozenset()), menu)
        question = add_on_question(
            package.label, [menu.label(i) for i in offered], priced.total_cents
        )
        for item_id in offered:
            cents = menu.add_on_price_cents[(item_id, "suv")]
            if cents != priced.total_cents:
                assert amount_words(cents) not in question


# --- 6.3, revision 29: the acknowledgement of a change (evidence 28 (a) and (b)) ------


def _heard(says):
    return [(s.kind, s.text) for s in says]


def _package_question(call):
    return (
        SpeechKind.ASK_PACKAGE,
        package_question(call.menu.package_question, [i.label for i in call.menu.packages]),
    )


ASKS_FOR_THE_VEHICLE = (SpeechKind.ASK_VEHICLE, ASK_VEHICLE)


def _changes_acknowledged(call):
    return [e for e in call.session.view if isinstance(e, ChangeAcknowledged)]


def test_the_ninth_runs_narrating_answer_is_acknowledged_by_the_session(call):
    narrated = "They said SUV, so I'll record that now."
    says = call.turn("An SUV.", [SetVehicleClass("suv"), SayPrice("exterior")], narrated)
    assert _heard(says) == [
        (SpeechKind.CHANGE_ACKNOWLEDGED, GOT_SUV),
        (SpeechKind.PRICE, "Exterior detail for your SUV is seventy five dollars."),
        _package_question(call),
    ]
    assert narrated not in _texts_heard_and_viewed(call)
    assert _changes_acknowledged(call) == [ChangeAcknowledged(SelectionView("suv", None, ()))]


def test_a_corrected_vehicle_is_acknowledged_as_what_the_quote_holds(call):
    call.turn("A sedan.", [SetVehicleClass("sedan")])
    apology = "Sorry about that, I've changed it to an SUV. Which package would you like?"
    says = call.turn("No, an SUV.", [SetVehicleClass("suv")], apology)
    assert _heard(says) == [(SpeechKind.CHANGE_ACKNOWLEDGED, GOT_SUV), _package_question(call)]
    assert _replies_viewed(call) == []


def test_a_package_alone_is_acknowledged_and_the_vehicle_asked_for(call):
    says = call.turn("The full detail.", [SetPackage("full")])
    assert _heard(says) == [
        (SpeechKind.CHANGE_ACKNOWLEDGED, "Got it, the full detail."),
        ASKS_FOR_THE_VEHICLE,
    ]


def test_a_price_asked_with_no_vehicle_asks_for_it_once_after_the_acknowledgement(call):
    says = call.turn("Full, with pet hair?", [SetPackage("full"), SayPrice("pet_hair")])
    assert _heard(says) == [
        (SpeechKind.CHANGE_ACKNOWLEDGED, "Got it, the full detail."),
        ASKS_FOR_THE_VEHICLE,
    ]


def test_an_add_on_held_is_named_after_the_vehicle(call):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    says = call.turn("Pet hair removal.", [AddAddOn("pet_hair")])
    assert _heard(says) == [
        (SpeechKind.CHANGE_ACKNOWLEDGED, "Got it, your SUV, with pet hair removal."),
        _package_question(call),
    ]
    assert _changes_acknowledged(call)[-1] == ChangeAcknowledged(
        SelectionView("suv", None, ("pet_hair",))
    )


def test_add_ons_alone_are_acknowledged_in_menu_order(call):
    # Added in the order opposite to the menu's.
    says = call.turn("Engine bay, pet hair.", [AddAddOn("engine_bay"), AddAddOn("pet_hair")])
    assert _heard(says) == [
        (SpeechKind.CHANGE_ACKNOWLEDGED, "Got it, pet hair removal and engine bay cleaning."),
        ASKS_FOR_THE_VEHICLE,
    ]
    # Once for the response, though two of its proposals changed the quote.
    assert len(_changes_acknowledged(call)) == 1


def test_removing_the_last_thing_the_quote_held_is_acknowledged_alone(call):
    call.turn("Pet hair.", [AddAddOn("pet_hair")])
    says = call.turn("No, forget it.", [RemoveAddOn("pet_hair")])
    assert _heard(says) == [(SpeechKind.CHANGE_ACKNOWLEDGED, "Got it."), ASKS_FOR_THE_VEHICLE]
    assert _changes_acknowledged(call)[-1] == ChangeAcknowledged(SelectionView(None, None, ()))


def test_a_money_shaped_reply_beside_a_change_is_not_screened(call):
    says = call.turn("An SUV.", [SetVehicleClass("suv")], "That will be fifty dollars.")
    assert _heard(says) == [(SpeechKind.CHANGE_ACKNOWLEDGED, GOT_SUV), _package_question(call)]
    assert FixedLineSpoken("neutral") not in call.session.view
    assert _replies_viewed(call) == []


@pytest.mark.parametrize("item", ["pet_hair", "boat_wax"], ids=["accepted-no-op", "rejected"])
def test_a_response_that_changes_nothing_keeps_its_reply_and_gets_no_acknowledgement(call, item):
    _with_an_suv(call)
    version = call.session.version
    says = call.turn("Drop that.", [RemoveAddOn(item)], "Sure.")
    assert _outcomes(call)[-1].accepted is (item == "pet_hair")
    assert call.session.version == version
    assert _heard(says) == [(SpeechKind.MODEL_REPLY, "Sure."), _package_question(call)]
    assert len(_changes_acknowledged(call)) == 1  # the SUV's, from the turn before


def test_a_price_answer_gets_no_acknowledgement_of_a_change(call):
    _with_an_suv(call)
    says = call.turn("How much is the full detail?", [SayPrice("full")], "That's on the menu.")
    assert _heard(says) == [
        (SpeechKind.MODEL_REPLY, "That's on the menu."),
        (SpeechKind.PRICE, price_text("full detail", "SUV", item_price("full", "suv", call.menu))),
        _package_question(call),
    ]
    assert len(_changes_acknowledged(call)) == 1


def test_a_change_that_completes_the_quote_gets_no_acknowledgement_of_a_change(call):
    _with_an_suv(call)
    says = call.turn("Full.", [SetPackage("full")])
    # The price line alone: it names everything the quote holds (32 (a)).
    assert _heard(says) == [(SpeechKind.PRICE_LINE, PRICE_SUV_FULL)]
    assert len(_changes_acknowledged(call)) == 1
    call.turn("Okay.", [])
    call.turn("No.", [])
    says = call.turn("Make it the exterior.", [SetPackage("exterior")])
    exterior = quote(Selection("suv", "exterior", frozenset()), call.menu)
    assert _heard(says) == [(SpeechKind.READ_BACK, read_back_text(exterior, "SUV"))]
    assert len(_changes_acknowledged(call)) == 1


def test_a_change_beside_a_hand_off_gets_no_acknowledgement(call):
    says = call.turn(
        "An SUV. I give up.", [SetVehicleClass("suv"), RequestHandoff("cannot_understand")]
    )
    assert call.session.state in (State.HANDOFF, State.ENDED)
    assert call.session.selection.vehicle_class == "suv"
    # 6.6: when the agent cannot go on, the closing line is all that is said.
    assert _kinds(says) == [SpeechKind.CANNOT_HELP]
    assert _changes_acknowledged(call) == []


def test_no_acknowledgement_of_a_change_states_an_amount(menu):
    # 28 (b): every selection of the sample menu that is not complete.
    count = 0
    mains = [
        (None, None),
        *((v.label, None) for v in menu.vehicle_classes),
        *((None, p.label) for p in menu.packages),
    ]
    for vehicle, package in mains:
        for size in range(len(menu.add_ons) + 1):
            for held in combinations(menu.add_ons, size):
                line = change_acknowledgement(vehicle, package, [a.label for a in held])
                assert line.startswith("Got it") and line.endswith(".")
                assert not is_money_shaped(line)
                assert not any(ch.isdigit() for ch in line)
                count += 1
    assert count == (1 + len(menu.vehicle_classes) + len(menu.packages)) * 2 ** len(menu.add_ons)
    with pytest.raises(ValueError, match="complete selection"):
        change_acknowledgement("SUV", "full detail", [])
