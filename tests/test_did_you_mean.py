""" "Did you mean a full detail?": contract 6.3 and 6.4 (revision 34), section
12 item 33 (d). The model names one package or add-on, and the call session
asks whether the caller meant it, in fixed words, as the last speech of the
response. It is a question that is not the quote's. The real call session
with the production menu and fixed lines."""

import pytest
from test_another_question import CONFIRM_QUESTION, heard, held_in, said_or_shown
from test_end_of_quote import MENU, Call, K, kinds

from phone_quote_agent.model_input import render, system_prompt
from phone_quote_agent.model_tools import decode, tool_definitions
from phone_quote_agent.model_view import (
    ChangeAcknowledged,
    MeantAsked,
    ModelReply,
    Reason,
    SelectionView,
    menu_view,
)
from phone_quote_agent.session import (
    AddAddOn,
    Confirm,
    DeclineOffMenu,
    DidYouMean,
    RemoveAddOn,
    RequestHandoff,
    SayPrice,
    SetPackage,
    SetVehicleClass,
    State,
)
from phone_quote_agent.spoken_lines import article, did_you_mean_line

FULL = (K.DID_YOU_MEAN, "Did you mean a full detail?")
CLAY = (K.DID_YOU_MEAN, "Did you mean clay bar and wax?")
REPLY = "Sorry, did you say a full detail?"
ASKED = (True, Reason.MEANT_ASKED)
NOT_ASKED = (False, Reason.MEANT_NOT_ASKED)
BOTH_ORDERS = pytest.mark.parametrize("reverse", [False, True], ids=["as-written", "reversed"])


def ordered(proposals, reverse):
    return list(reversed(proposals)) if reverse else proposals


def outcomes(call, proposals):
    """The outcome of each proposal of the last response, by its type."""
    return dict(zip([type(p) for p in proposals], call.results(len(proposals)), strict=True))


def asked(call):
    return [e.item for e in call.session.view if isinstance(e, MeantAsked)]


def in_state(state):
    """A call with nothing left to collect, and the quote's own line last."""
    call = Call()
    if state is State.COLLECTING:
        call.at_add_on_question()
        version = call.session.version
    elif state is State.READ_BACK:
        version = call.read_back()
    else:
        version = call.confirmed()
    assert call.session.state is state and not call.session.held
    return call, version


# --- the words ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("item", "line"),
    [
        ("exterior", "Did you mean an exterior detail?"),
        ("interior", "Did you mean an interior detail?"),
        ("full", "Did you mean a full detail?"),
        ("pet_hair", "Did you mean pet hair removal?"),
        ("engine_bay", "Did you mean engine bay cleaning?"),
        ("headlight_restoration", "Did you mean headlight restoration?"),
        ("clay_wax", "Did you mean clay bar and wax?"),
        ("odor_treatment", "Did you mean odor treatment?"),
    ],
)
def test_the_words_for_each_package_and_add_on_of_the_sample_menu(item, line):
    call = Call().vehicle_only()
    assert heard(call.turn([DidYouMean(item)])) == [(K.DID_YOU_MEAN, line)]
    assert asked(call) == [item]


def test_every_package_and_add_on_of_the_menu_has_a_case_above():
    cases = test_the_words_for_each_package_and_add_on_of_the_sample_menu.pytestmark[0].args[1]
    assert {item for item, _ in cases} == MENU.package_ids() | MENU.add_on_ids()


@pytest.mark.parametrize(
    ("label", "word"),
    [
        ("all-over detail", "an"),
        ("exterior detail", "an"),
        ("interior detail", "an"),
        ("outside wash", "an"),
        ("underbody wash", "an"),
        ("Interior detail", "an"),
        ("full detail", "a"),
        ("hand wash", "a"),
        ("yearly detail", "a"),
        ("wash", "a"),
        ("4 wheel wash", "a"),
    ],
)
def test_a_package_takes_an_before_a_e_i_o_u_and_a_before_any_other_letter(label, word):
    assert article(label) == word
    assert did_you_mean_line(label, package=True) == f"Did you mean {word} {label}?"
    assert did_you_mean_line(label, package=False) == f"Did you mean {label}?"


# --- what it names --------------------------------------------------------------------


@pytest.mark.parametrize("item", ["suv", "boat", "", None, 7, ["full"]], ids=repr)
def test_a_vehicle_class_an_id_not_on_the_menu_and_a_missing_id_are_rejected(item):
    call = Call().vehicle_only()
    says = call.turn([DidYouMean(item)])
    assert call.results(1) == [(False, Reason.NOT_PRICED_ITEM)]
    # Nothing was asked for the model, so the next question is.
    assert kinds(says) == [K.ASK_PACKAGE]
    assert asked(call) == []
    assert not call.session.held


def test_a_rejected_one_leaves_the_reply_to_be_spoken():
    call = Call().vehicle_only()
    says = call.turn([DidYouMean("suv")], "Is that an SUV or a car?")
    assert heard(says) == [(K.MODEL_REPLY, "Is that an SUV or a car?")]


# --- its place ------------------------------------------------------------------------


def test_with_the_quote_incomplete_it_takes_the_place_of_the_next_question():
    call = Call()
    says = call.turn([DidYouMean("full")], REPLY, caller_text="4 detail.")
    assert heard(says) == [FULL]
    assert call.results(1) == [ASKED]
    # `held` is for a quote with nothing left to collect.
    assert not call.session.held and not call.session.quote_asked
    assert call.session.version == 0
    # The reply text beside it is not spoken and not recorded.
    assert not said_or_shown(call, REPLY)
    assert not any(isinstance(e, ModelReply) for e in call.session.view)
    # Their yes is the model's to act on.
    says = call.turn([SetPackage("full")], caller_text="Yes.")
    assert heard(says)[0] == (K.CHANGE_ACKNOWLEDGED, "Got it, the full detail.")


@BOTH_ORDERS
def test_beside_the_vehicle_it_follows_the_acknowledgement(reverse):
    call = Call()
    proposals = ordered([SetVehicleClass("suv", "Grand Cherokee"), DidYouMean("full")], reverse)
    says = call.turn(proposals, REPLY, caller_text="A Grand Cherokee, 4 detail.")
    assert heard(says) == [(K.CHANGE_ACKNOWLEDGED, "Got it, your Grand Cherokee."), FULL]
    assert outcomes(call, proposals) == {SetVehicleClass: (True, Reason.CHANGED), DidYouMean: ASKED}
    assert not said_or_shown(call, REPLY)


# --- with other proposals of the same response -------------------------------------------


@BOTH_ORDERS
def test_a_set_package_beside_a_line_that_names_a_package_is_heard_without_it(reverse):
    call = Call().vehicle_only()
    proposals = ordered([SetPackage("exterior"), DidYouMean("full")], reverse)
    says = call.turn(proposals, REPLY)
    assert kinds(says) == [K.PRICE_LINE]
    assert outcomes(call, proposals) == {SetPackage: (True, Reason.CHANGED), DidYouMean: NOT_ASKED}
    assert asked(call) == []
    assert not call.session.held


@BOTH_ORDERS
def test_a_set_package_of_the_package_the_quote_holds_settles_it_too(reverse):
    call = Call()
    call.turn([SetPackage("exterior")])
    proposals = ordered([SetPackage("exterior"), DidYouMean("full")], reverse)
    says = call.turn(proposals)
    assert kinds(says) == [K.ASK_VEHICLE]
    assert outcomes(call, proposals) == {SetPackage: (True, Reason.NO_OP), DidYouMean: NOT_ASKED}


@BOTH_ORDERS
def test_a_rejected_set_package_settles_nothing(reverse):
    call = Call().vehicle_only()
    proposals = ordered([SetPackage("boat"), DidYouMean("full")], reverse)
    assert heard(call.turn(proposals)) == [FULL]
    assert outcomes(call, proposals) == {SetPackage: (False, Reason.NOT_IN_MENU), DidYouMean: ASKED}


@BOTH_ORDERS
def test_a_set_package_beside_a_line_that_names_an_add_on_is_acknowledged_first(reverse):
    """ "A full detail with the play bar": the package is set and the add-on
    is asked about."""
    call = Call().vehicle_only()
    proposals = ordered([SetPackage("full"), DidYouMean("clay_wax")], reverse)
    says = call.turn(proposals, REPLY)
    assert heard(says) == [(K.CHANGE_ACKNOWLEDGED, "Got it, the full detail for your SUV."), CLAY]
    assert outcomes(call, proposals) == {SetPackage: (True, Reason.CHANGED), DidYouMean: ASKED}
    # The line holds the price line: nothing of 6.2 rule 2 is spoken.
    assert call.session.held
    assert call.session.selection.package == "full"


@BOTH_ORDERS
@pytest.mark.parametrize("changes", ["adds", "adds-again", "removes", "removes-nothing"])
def test_a_change_to_the_add_on_it_names_is_heard_without_it(changes, reverse):
    call = Call().vehicle_only()
    if changes in ("adds-again", "removes"):
        call.turn([AddAddOn("clay_wax")])
    change = (AddAddOn if changes.startswith("adds") else RemoveAddOn)("clay_wax")
    proposals = ordered([change, DidYouMean("clay_wax")], reverse)
    says = call.turn(proposals)
    assert K.DID_YOU_MEAN not in kinds(says)
    assert kinds(says)[-1] is K.ASK_PACKAGE
    assert outcomes(call, proposals)[DidYouMean] == NOT_ASKED
    assert outcomes(call, proposals)[type(change)][0] is True
    assert asked(call) == []


@BOTH_ORDERS
@pytest.mark.parametrize("change", [AddAddOn("pet_hair"), RemoveAddOn("pet_hair")], ids=repr)
def test_a_change_to_another_add_on_leaves_it_asked(change, reverse):
    call = Call().vehicle_only()
    call.turn([AddAddOn("pet_hair")] if isinstance(change, RemoveAddOn) else [])
    proposals = ordered([change, DidYouMean("clay_wax")], reverse)
    says = call.turn(proposals)
    assert kinds(says) == [K.CHANGE_ACKNOWLEDGED, K.DID_YOU_MEAN]
    assert heard(says)[-1] == CLAY


@BOTH_ORDERS
@pytest.mark.parametrize("cause", [AddAddOn("clay_wax"), SayPrice("pet_hair")], ids=repr)
def test_a_response_that_causes_the_add_on_price_line_is_heard_without_it(cause, reverse):
    """That line is the last speech and asks its own question."""
    call = Call().at_add_on_question()
    proposals = ordered([cause, DidYouMean("full")], reverse)
    says = call.turn(proposals, REPLY)
    assert kinds(says) == [K.ADD_ON_PRICE_LINE]
    assert outcomes(call, proposals)[DidYouMean] == NOT_ASKED
    assert asked(call) == []
    assert not call.session.held


@BOTH_ORDERS
def test_a_response_that_repeats_the_add_on_price_line_is_heard_without_it(reverse):
    call = Call().at_add_on_question()
    [line] = call.turn([AddAddOn("clay_wax")])
    version = call.session.version
    proposals = ordered([Confirm(version), DidYouMean("full")], reverse)
    says = call.turn(proposals, caller_text="Yes.")
    # A yes sent as `confirm`: they hear the line again, without the
    # description, and no other question.
    assert line.text.startswith("Our clay bar treatment comes with a hand wax. ")
    assert heard(says) == [
        (
            K.ADD_ON_PRICE_LINE,
            "Clay bar and wax is an additional seventy five dollars, which would bring your "
            "total to one hundred fifty dollars. Would you like me to include that?",
        )
    ]
    assert outcomes(call, proposals) == {
        Confirm: (False, Reason.ANOTHER_QUESTION),
        DidYouMean: NOT_ASKED,
    }
    assert call.session.add_on_price_question == ("clay_wax",)
    assert asked(call) == []


@BOTH_ORDERS
def test_a_line_the_response_causes_is_said_in_place_of_the_repeat(reverse):
    """The plan decides the repeat (6.3, "A yes to another question"): a
    response that asks about another add-on gets that add-on's line."""
    call = Call().at_add_on_question()
    call.turn([AddAddOn("clay_wax")])
    proposals = ordered([Confirm(call.session.version), SayPrice("pet_hair")], reverse)
    says = call.turn(proposals, caller_text="Yes. And the pet hair?")
    assert kinds(says) == [K.ADD_ON_PRICE_LINE]
    assert "Pet hair removal" in says[0].text and "Clay bar" not in says[0].text
    assert call.session.add_on_price_question == ("pet_hair",)


@BOTH_ORDERS
def test_a_confirm_beside_it_is_rejected_and_the_line_is_spoken(reverse):
    call = Call()
    version = call.read_back()
    proposals = ordered([Confirm(version), DidYouMean("full")], reverse)
    says = call.turn(proposals, "Great, you're confirmed!", caller_text="Yes, the 4 detail.")
    assert heard(says) == [FULL]
    assert outcomes(call, proposals) == {
        Confirm: (False, Reason.ASKED_ANOTHER_QUESTION),
        DidYouMean: ASKED,
    }
    assert call.session.snapshots == {}
    assert call.session.state is State.READ_BACK
    assert call.session.held and not call.session.quote_asked
    assert not said_or_shown(call, "confirmed!")


@BOTH_ORDERS
def test_a_confirm_beside_one_that_is_not_asked_is_tested_as_usual(reverse):
    """Rule 5 reads the line that is spoken, not the proposal."""
    call = Call()
    version = call.read_back()
    proposals = ordered([Confirm(version), DidYouMean("suv")], reverse)
    says = call.turn(proposals, caller_text="Yes.")
    assert kinds(says) == [K.CONFIRMATION]
    assert outcomes(call, proposals)[Confirm] == (True, Reason.CONFIRMED)


@BOTH_ORDERS
def test_a_second_one_is_rejected(reverse):
    call = Call().vehicle_only()
    proposals = ordered([DidYouMean("full"), DidYouMean("interior")], reverse)
    says = call.turn(proposals)
    first = MENU.label(proposals[0].item)
    assert heard(says) == [(K.DID_YOU_MEAN, did_you_mean_line(first, package=True))]
    assert call.results(2) == [ASKED, (False, Reason.SECOND_DID_YOU_MEAN)]
    assert asked(call) == [proposals[0].item]


def test_one_that_names_nothing_askable_is_not_the_first():
    call = Call().vehicle_only()
    says = call.turn([DidYouMean("suv"), DidYouMean("full")])
    assert heard(says) == [FULL]
    assert call.results(2) == [(False, Reason.NOT_PRICED_ITEM), ASKED]


@BOTH_ORDERS
def test_a_hand_off_beside_it_is_heard_without_it(reverse):
    call = Call().vehicle_only()
    proposals = ordered([DidYouMean("full"), RequestHandoff("cannot_understand")], reverse)
    says = call.turn(proposals, REPLY)
    assert kinds(says) == [K.CANNOT_HELP]
    # Nothing after a hand-off is applied; before it, the line is not asked.
    assert outcomes(call, proposals) == {
        DidYouMean: (False, Reason.HANDING_OFF) if reverse else NOT_ASKED,
        RequestHandoff: (True, Reason.HANDOFF_STARTED),
    }
    assert call.session.state is State.HANDOFF
    assert asked(call) == []


@BOTH_ORDERS
@pytest.mark.parametrize("add_on", [None, "clay_wax"], ids=["no-add-on", "with-an-add-on"])
def test_with_a_complete_quote_a_change_beside_it_is_acknowledged_first(add_on, reverse):
    """ "It's a van, and 4 detail." The line holds the price line and the
    read-back, so without the acknowledgement the change would not be heard."""
    call = Call()
    call.read_back(add_on)
    proposals = ordered([SetVehicleClass("van"), DidYouMean("full")], reverse)
    says = call.turn(proposals, REPLY, caller_text="It's a van, and 4 detail.")
    sentence = "Got it, the exterior detail for your van"
    sentence += ", with clay bar and wax." if add_on else "."
    assert heard(says) == [(K.CHANGE_ACKNOWLEDGED, sentence), FULL]
    assert outcomes(call, proposals) == {SetVehicleClass: (True, Reason.CHANGED), DidYouMean: ASKED}
    assert call.session.state is State.COLLECTING and call.session.held
    # The view records what the sentence said the quote holds: all of it.
    held = SelectionView("van", "exterior", ("clay_wax",) if add_on else ())
    assert [e for e in call.session.view if isinstance(e, ChangeAcknowledged)][-1].held == held
    # Their answer ends the hold, and the read-back of the changed quote follows.
    assert kinds(call.turn([], caller_text="No, the exterior.")) == [K.READ_BACK]


@BOTH_ORDERS
@pytest.mark.parametrize(
    ("other", "kind", "outcome"),
    [
        (SayPrice("interior"), K.PRICE, (True, Reason.PRICE_ANSWER)),
        (DeclineOffMenu(), K.OFF_MENU, (True, Reason.OFF_MENU_LINE)),
        (RequestHandoff("caller_asked"), K.NO_ONE_AVAILABLE, (True, Reason.NO_ONE_AVAILABLE)),
    ],
    ids=["say-price", "decline-off-menu", "caller-asked"],
)
def test_another_proposals_line_comes_first_and_this_one_last(other, kind, outcome, reverse):
    call = Call().vehicle_only()
    proposals = ordered([other, DidYouMean("full")], reverse)
    says = call.turn(proposals, REPLY)
    assert kinds(says) == [kind, K.DID_YOU_MEAN]
    assert heard(says)[-1] == FULL
    assert outcomes(call, proposals) == {type(other): outcome, DidYouMean: ASKED}
    assert not said_or_shown(call, REPLY)


@BOTH_ORDERS
def test_a_hand_off_request_that_is_rejected_leaves_it_asked(reverse):
    call = Call().vehicle_only()
    proposals = ordered([DidYouMean("full"), RequestHandoff("because")], reverse)
    assert heard(call.turn(proposals)) == [FULL]
    assert outcomes(call, proposals) == {
        DidYouMean: ASKED,
        RequestHandoff: (False, Reason.UNKNOWN_HANDOFF_REASON),
    }


@BOTH_ORDERS
@pytest.mark.parametrize("state", [State.READ_BACK, State.CONFIRMED], ids=lambda s: s.value)
def test_beside_a_yes_to_the_models_own_question_it_is_still_the_last_speech(state, reverse):
    """The `confirm` is a yes to the question that held, which is the reason
    given, and no confirmation line or confirm question follows the line."""
    call = held_in(state)
    version = call.session.version
    snapshots = dict(call.session.snapshots)
    proposals = ordered([Confirm(version), DidYouMean("full")], reverse)
    says = call.turn(proposals, caller_text="Yes, the 4 detail.")
    assert heard(says) == [FULL]
    assert outcomes(call, proposals) == {
        Confirm: (False, Reason.ANOTHER_QUESTION),
        DidYouMean: ASKED,
    }
    assert call.session.snapshots == snapshots
    assert call.session.held and call.session.state is state


def test_a_name_alone_beside_it_is_acknowledged_first():
    call = Call().vehicle_only()
    says = call.turn(
        [SetVehicleClass("suv", "Wagoneer"), DidYouMean("full")],
        caller_text="It's a Wagoneer, 4 detail.",
    )
    assert heard(says) == [(K.CHANGE_ACKNOWLEDGED, "Got it, your Wagoneer."), FULL]


# --- the add-on price question ------------------------------------------------------------


def test_it_leaves_the_add_on_price_question_and_the_next_add_is_applied():
    call = Call().at_add_on_question()
    assert kinds(call.turn([AddAddOn("clay_wax")])) == [K.ADD_ON_PRICE_LINE]
    assert call.session.add_on_price_question == ("clay_wax",)
    says = call.turn([DidYouMean("clay_wax")], caller_text="The play bar?")
    assert heard(says) == [CLAY]
    assert call.session.add_on_price_question == ("clay_wax",)
    says = call.turn([AddAddOn("clay_wax")], caller_text="Yes.")
    assert call.results(1) == [(True, Reason.CHANGED)]
    assert kinds(says) == [K.READ_BACK]
    assert "clay_wax" in call.session.selection.add_ons


# --- by state, alone in its response ------------------------------------------------------

STATES = pytest.mark.parametrize(
    "state", [State.COLLECTING, State.READ_BACK, State.CONFIRMED], ids=lambda s: s.value
)
# What is heard once the hold has ended, by state (6.3, "Held").
AFTER = {State.COLLECTING: K.READ_BACK, State.READ_BACK: K.CONFIRM_QUESTION}


@STATES
def test_with_nothing_left_to_collect_it_holds_and_is_not_the_quotes_question(state):
    call, version = in_state(state)
    snapshots = dict(call.session.snapshots)
    says = call.turn([DidYouMean("full")], REPLY, caller_text="Make it the 4 detail.")
    # Nothing of 6.2 rule 2 is spoken, and no confirm question on top of it.
    assert heard(says) == [FULL]
    assert call.results(1) == [ASKED]
    assert call.session.held and not call.session.quote_asked
    assert (call.session.state, call.session.version) == (state, version)
    # A `confirm` next is a yes to this question: no snapshot is taken or changed.
    says = call.turn([Confirm(version)], caller_text="Yes.")
    assert call.results(1) == [(False, Reason.ANOTHER_QUESTION)]
    assert call.session.snapshots == snapshots
    assert call.session.version == version
    assert call.session.state is not State.CONFIRMED or state is State.CONFIRMED


@STATES
def test_the_hold_ends_with_the_result_of_their_answer(state):
    call, _ = in_state(state)
    call.turn([DidYouMean("full")])
    says = call.turn([], caller_text="No.")
    assert not call.session.held
    assert kinds(says) == [AFTER.get(state, K.CONFIRMATION)]
    if state is State.READ_BACK:
        assert heard(says) == [CONFIRM_QUESTION]


@STATES
def test_the_hold_ends_when_an_interrupt_abandons_their_answers_request(state):
    call, _ = in_state(state)
    call.turn([DidYouMean("full")])
    call.session.on_interrupt()  # they talk over nothing: no request was due
    assert call.session.held
    call._take(call.session.on_prompt("No.", last=True))
    call.session.on_interrupt()  # abandons the request for "No."
    assert not call.session.held


@STATES
def test_it_does_not_hold_before_it_is_sent(state):
    """`held` becomes true when the line's last token has been sent, not when
    the line is queued behind other speech."""
    call, _ = in_state(state)
    call.ask("How much is the interior? And the 4 detail?")
    [price] = call.answer([SayPrice("interior"), DidYouMean("full")])
    assert price.kind is K.PRICE
    assert not call.session.held
    call.hear(price.text)
    assert heard(call.sent[-1:]) == [FULL]
    assert call.session.held


# --- what the model is shown --------------------------------------------------------------


def notes(call):
    call.ask("Okay.")
    return [
        block["text"]
        for message in render(call.session.view, menu_view(MENU))
        if isinstance(message["content"], list)
        for block in message["content"]
        if block["type"] == "text" and block["text"].startswith("(")
    ]


@pytest.mark.parametrize(
    ("item", "named"),
    [
        ("full", "the package full detail (id full)"),
        ("clay_wax", "the add-on clay bar and wax (id clay_wax)"),
    ],
)
def test_the_note_says_what_was_asked_and_that_nothing_changed(item, named):
    call = Call().vehicle_only()
    call.turn([DidYouMean(item)])
    note = f"(You asked them whether they meant {named}. Nothing in their quote changed.)"
    assert notes(call).count(note) == 1


def test_the_tool_call_and_its_result_are_shown():
    call = Call().vehicle_only()
    call.turn([DidYouMean("full"), DidYouMean("interior")])
    call.ask("Okay.")
    blocks = [
        block
        for message in render(call.session.view, menu_view(MENU))
        for block in message["content"]
        if block["type"] in ("tool_use", "tool_result")
    ][-4:]
    assert [b.get("input") or b["content"] for b in blocks] == [
        {"item": "full"},
        {"item": "interior"},
        "accepted: they were asked whether they meant it",
        "only the first did_you_mean of a reply is asked",
    ]
    assert [b.get("is_error", False) for b in blocks] == [False, False, False, True]


def test_the_tool_names_packages_and_add_ons_and_no_vehicle_class():
    [tool] = [d for d in tool_definitions(menu_view(MENU)) if d["name"] == "did_you_mean"]
    assert tool["strict"] is True
    assert tool["input_schema"] == {
        "type": "object",
        "properties": {
            "item": {
                "type": "string",
                "enum": [
                    "exterior",
                    "interior",
                    "full",
                    "pet_hair",
                    "engine_bay",
                    "headlight_restoration",
                    "clay_wax",
                    "odor_treatment",
                ],
            }
        },
        "required": ["item"],
        "additionalProperties": False,
    }
    assert "changes nothing in their quote" in tool["description"]
    assert decode("did_you_mean", {"item": "full"}) == DidYouMean("full")
    assert decode("did_you_mean", {}) == DidYouMean(None)


def test_the_system_prompt_says_when_to_call_it_and_what_to_do_with_the_answer():
    prompt = " ".join(system_prompt(menu_view(MENU)).split())
    assert (
        "When you are not sure which package or add-on they named, call did_you_mean for "
        "the one you think they meant, and write no reply beside it: they are asked "
        "whether they meant it, for you. Then act on their answer: if they say yes, call "
        "set_package or add_add_on for it."
    ) in prompt
    assert (
        "Call confirm for nothing else: never for a yes to a question about an add-on, to "
        "did_you_mean, or to a question of your own."
    ) in prompt
