"""A change of the name alone: contract 6.3 (revision 34), section 12 item 33
(c), second part. "No, it's a Wagoneer" changes no version and no snapshot,
the reply text beside it is not spoken, and the caller hears the name: in the
price line or the read-back when one is the next speech, and otherwise in
"Got it, your Wagoneer." first. The real call session with the production
menu and fixed lines."""

import pytest
from test_another_question import heard, said_or_shown
from test_end_of_quote import Call, K, kinds

from phone_quote_agent.model_view import (
    ChangeAcknowledged,
    ModelReply,
    NameAcknowledged,
    Reason,
    SelectionView,
)
from phone_quote_agent.session import (
    Confirm,
    SayPrice,
    SetPackage,
    SetVehicleClass,
    State,
)

WAGONEER = "No, it's a Wagoneer."
GOT_IT = (K.CHANGE_ACKNOWLEDGED, "Got it, your Wagoneer.")
REPLY = "Sure, I've updated that to a Wagoneer for you!"
RENAME = SetVehicleClass("suv", "Wagoneer")


def unchanged(call, version, snapshots):
    return (call.session.version, call.session.snapshots) == (version, snapshots)


def frozen(call):
    return call.session.version, dict(call.session.snapshots)


# --- COLLECTING --------------------------------------------------------------------


def test_with_nothing_naming_the_vehicle_next_it_is_acknowledged_first():
    call = Call().vehicle_only()
    version, snapshots = frozen(call)
    says = call.turn([RENAME], REPLY, caller_text=WAGONEER)
    assert heard(says) == [GOT_IT, (K.ASK_PACKAGE, call.sent[-1].text)]
    assert call.session.vehicle_name == "Wagoneer"
    assert unchanged(call, version, snapshots)
    assert call.results(1) == [(True, Reason.NO_OP)]
    # The reply text beside it is not spoken and not recorded.
    assert not said_or_shown(call, REPLY)
    assert not any(isinstance(e, ModelReply) for e in call.session.view)
    # The view records it by a marker of its own, which holds no name. The
    # acknowledgement of the vehicle class, a turn earlier, is the only other.
    marks = [e for e in call.session.view if isinstance(e, ChangeAcknowledged | NameAcknowledged)]
    assert marks == [ChangeAcknowledged(SelectionView("suv", None, ())), NameAcknowledged()]


def test_with_the_add_on_question_next_it_is_acknowledged_first():
    call = Call().at_price_line()
    version, snapshots = frozen(call)
    says = call.turn([RENAME], REPLY, caller_text="Sounds good. It's a Wagoneer, by the way.")
    assert kinds(says) == [K.CHANGE_ACKNOWLEDGED, K.ASK_ADD_ONS]
    assert heard(says)[0] == GOT_IT
    assert unchanged(call, version, snapshots)
    assert not said_or_shown(call, REPLY)


def test_with_a_price_line_next_the_price_line_acknowledges_it():
    call = Call().vehicle_only()
    call.ask("The exterior.")
    # They go on speaking, so the price line waits for them to finish.
    call._take(call.session.on_prompt("No wait", last=False))
    assert call.answer([SetPackage("exterior")]) == []
    version, snapshots = frozen(call)
    call._take(call.session.on_prompt("No wait, it's a Wagoneer.", last=True))
    says = call.answer([RENAME], REPLY)
    assert heard(says) == [
        (
            K.PRICE_LINE,
            "Got it. The exterior detail for your Wagoneer is seventy five dollars. "
            "How does that sound?",
        )
    ]
    assert unchanged(call, version, snapshots)
    assert not said_or_shown(call, REPLY)
    assert not said_or_shown(call, "Got it, your Wagoneer.")


def test_with_the_read_back_next_the_read_back_acknowledges_it():
    call = Call().at_add_on_question()
    version, snapshots = frozen(call)
    says = call.turn([RENAME], REPLY, caller_text="No thanks. It's a Wagoneer, by the way.")
    assert kinds(says) == [K.READ_BACK]
    assert "Exterior detail for your Wagoneer, seventy five dollars." in says[0].text
    assert unchanged(call, version, snapshots)
    assert not said_or_shown(call, REPLY)


def test_a_price_answer_beside_it_does_not_take_the_acknowledgements_place():
    call = Call().vehicle_only()
    says = call.turn(
        [RENAME, SayPrice("full")], REPLY, caller_text=WAGONEER + " How much is the full detail?"
    )
    assert heard(says)[:2] == [
        GOT_IT,
        (K.PRICE, "Full detail for your Wagoneer is one hundred seventy dollars."),
    ]


def test_a_price_answer_before_the_read_back_leaves_the_acknowledgement_first():
    # The read-back is due, and it is not the next speech of this response.
    call = Call().at_add_on_question()
    says = call.turn(
        [RENAME, SayPrice("full")],
        REPLY,
        caller_text="No thanks. It's a Wagoneer. How much is the full detail?",
    )
    assert kinds(says) == [K.CHANGE_ACKNOWLEDGED, K.PRICE, K.READ_BACK]
    assert heard(says)[0] == GOT_IT


def test_it_does_not_jump_ahead_of_speech_still_waiting_from_an_earlier_response():
    call = Call().vehicle_only()
    first = len(call.sent)
    call.ask("How much are the full and the interior?")
    call.answer([SayPrice("full"), SayPrice("interior")])
    # The first answer is being said; the second and the package question
    # wait behind it.
    assert kinds(call.sent[first:]) == [K.PRICE]
    call.ask(WAGONEER)
    call.answer([RENAME], REPLY)
    at = first
    while at < len(call.sent):
        call.hear(call.sent[at].text)
        at += 1
    # The earlier response's lines are all said first, in their order.
    assert kinds(call.sent[first:]) == [
        K.PRICE,
        K.PRICE,
        K.ASK_PACKAGE,
        K.CHANGE_ACKNOWLEDGED,
        K.ASK_PACKAGE,
    ]
    assert call.sent[first + 3].text == "Got it, your Wagoneer."


# --- READ_BACK(v), CONFIRMED(v) ---------------------------------------------------------


def test_after_a_read_back_the_confirm_question_follows_and_the_next_yes_confirms():
    call = Call()
    version = call.read_back()
    snapshots = dict(call.session.snapshots)
    says = call.turn([RENAME], REPLY, caller_text=WAGONEER)
    assert heard(says) == [GOT_IT, (K.CONFIRM_QUESTION, call.sent[-1].text)]
    assert call.session.state is State.READ_BACK
    assert call.session.state_version == version
    assert unchanged(call, version, snapshots)
    assert not said_or_shown(call, REPLY)
    # The next yes confirms the version that was read.
    says = call.turn([Confirm(version)], caller_text="Yes.")
    assert call.results(1) == [(True, Reason.CONFIRMED)]
    assert kinds(says) == [K.CONFIRMATION]
    assert call.session.state is State.CONFIRMED


@pytest.mark.parametrize("order", [0, 1])
def test_beside_an_accepted_confirm_the_confirmation_line_follows_it(order):
    call = Call()
    version = call.read_back()
    proposals = [RENAME, Confirm(version)]
    if order:
        proposals.reverse()
    says = call.turn(proposals, REPLY, caller_text="Yes. It's a Wagoneer, by the way.")
    assert kinds(says) == [K.CHANGE_ACKNOWLEDGED, K.CONFIRMATION]
    assert heard(says)[0] == GOT_IT
    assert call.session.state is State.CONFIRMED
    assert call.session.version == version
    assert "Wagoneer" not in repr(call.session.snapshots[version])
    assert not said_or_shown(call, REPLY)


def test_once_confirmed_nothing_follows_it():
    call = Call()
    version = call.confirmed()
    snapshots = dict(call.session.snapshots)
    says = call.turn([RENAME], REPLY, caller_text=WAGONEER)
    assert heard(says) == [GOT_IT]
    assert call.session.state is State.CONFIRMED
    assert unchanged(call, version, snapshots)
    assert not said_or_shown(call, REPLY)


# --- what is not a change of the name alone ------------------------------------------------


def test_the_same_name_again_is_no_change_and_the_reply_is_spoken():
    call = Call().vehicle_only()
    call.turn([RENAME], caller_text=WAGONEER)
    says = call.turn([RENAME], "Which package would you like?", caller_text="Yes, a Wagoneer.")
    assert heard(says) == [(K.MODEL_REPLY, "Which package would you like?")]


def test_a_refused_name_is_no_change_and_the_reply_is_spoken():
    call = Call().vehicle_only()
    says = call.turn(
        [SetVehicleClass("suv", "Honda Civic")],
        "Which package would you like?",
        caller_text=WAGONEER,
    )
    assert heard(says) == [(K.MODEL_REPLY, "Which package would you like?")]
    assert call.session.vehicle_name is None


def test_a_name_beside_a_change_of_the_quote_is_acknowledged_as_that_change():
    call = Call().vehicle_only()
    says = call.turn([SetVehicleClass("truck", "Wagoneer")], REPLY, caller_text=WAGONEER)
    assert heard(says)[0] == GOT_IT
    assert call.results(1) == [(True, Reason.CHANGED)]
    acknowledged = [e for e in call.session.view if isinstance(e, ChangeAcknowledged)]
    assert acknowledged[-1] == ChangeAcknowledged(SelectionView("truck", None, ()))
