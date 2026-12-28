"""The caller's name for the vehicle, as the model is shown it: contract 6.3
and 6.4 (revision 34), section 12 item 33 (a) and (b). The real call session
with the production menu, rendered by the production input builder."""

import json

import pytest
from test_end_of_quote import MENU, Call

from phone_quote_agent.model_input import (
    NAME_ACKNOWLEDGED_NOTE,
    NAME_NOT_USED_NOTE,
    render,
    system_prompt,
)
from phone_quote_agent.model_view import menu_view
from phone_quote_agent.money_shape import is_money_shaped
from phone_quote_agent.session import Confirm, SetPackage, SetVehicleClass

JEEP = "I have a 2017 Jeep Cherokee... Grand Cherokee."
VIEW = menu_view(MENU)


def messages(call):
    """The model's input for the caller's next turn."""
    call.ask("Okay.")
    return render(call.session.view, VIEW)


def blocks(rendered, kind):
    return [
        block
        for message in rendered
        if isinstance(message["content"], list)
        for block in message["content"]
        if block["type"] == kind
    ]


def notes(rendered):
    return [block["text"] for block in blocks(rendered, "text") if block["text"].startswith("(")]


def quote_notes(rendered):
    return [note for note in notes(rendered) if note.startswith("(The quote now holds:")]


# --- the outcome ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "result"),
    [
        # A name that was used adds nothing: the quote note carries it.
        ("Grand Cherokee", "accepted: changed"),
        ("Honda Civic", f"accepted: changed; {NAME_NOT_USED_NOTE}"),
        ("", f"accepted: changed; {NAME_NOT_USED_NOTE}"),
        (None, "accepted: changed"),
    ],
)
def test_the_tool_result_says_whether_the_name_was_used(name, result):
    call = Call()
    call.turn([SetVehicleClass("suv", name)], caller_text=JEEP)
    [shown] = blocks(messages(call), "tool_result")
    assert shown["content"] == result
    assert "is_error" not in shown


def test_the_words_of_the_outcome_are_fixed_and_say_what_a_name_must_be():
    assert NAME_NOT_USED_NOTE == "the name was not used: a name must be words they said"


def test_a_refused_name_beside_the_class_the_quote_holds_is_said_too():
    call = Call()
    call.turn([SetVehicleClass("suv", "Grand Cherokee")], caller_text=JEEP)
    call.turn([SetVehicleClass("suv", "Honda Civic")], caller_text="Yes, an SUV.")
    shown = blocks(messages(call), "tool_result")
    # It does not say the call holds no name: the earlier one is kept.
    assert [s["content"] for s in shown] == [
        "accepted: changed",
        f"accepted: no_op; {NAME_NOT_USED_NOTE}",
    ]
    assert call.session.vehicle_name == "Grand Cherokee"


def test_a_rejected_proposal_says_nothing_about_its_name():
    call = Call()
    call.turn([SetVehicleClass("tank", "Jeep")], caller_text="A Jeep tank.")
    [shown] = blocks(messages(call), "tool_result")
    assert shown == {
        "type": "tool_result",
        "tool_use_id": shown["tool_use_id"],
        "content": "id is not in the menu",
        "is_error": True,
    }


@pytest.mark.parametrize("name", ["Grand Cherokee", "Honda Civic"])
def test_the_tool_call_shown_holds_the_id_and_no_name(name):
    """6.3: a recorded argument is a value from a closed set, so no text the
    model wrote reaches its later input through a proposal."""
    call = Call()
    call.turn([SetVehicleClass("suv", name)], caller_text=JEEP)
    [shown] = blocks(messages(call), "tool_use")
    assert shown["input"] == {"id": "suv"}


def test_a_refused_name_is_nowhere_in_the_models_input():
    call = Call()
    call.turn([SetVehicleClass("suv", "Honda Civic")], caller_text=JEEP)
    assert "Honda" not in json.dumps(messages(call))


# --- the quote note -------------------------------------------------------------------


def test_the_quote_note_adds_the_name_after_the_label():
    call = Call()
    call.turn([SetVehicleClass("suv", "2017 Jeep Grand Cherokee")], caller_text=JEEP)
    first, second = quote_notes(messages(call))
    # Recorded before their words: the quote held nothing then.
    assert first == "(The quote now holds: vehicle class not set; package not set; add-ons none.)"
    assert second == (
        '(The quote now holds: vehicle class SUV (id suv), which they called "2017 Jeep '
        'Grand Cherokee"; package not set; add-ons none.)'
    )


def test_a_quote_note_without_a_name_is_as_it_was():
    call = Call()
    call.turn([SetVehicleClass("suv")], caller_text=JEEP)
    assert quote_notes(messages(call))[-1] == (
        "(The quote now holds: vehicle class SUV (id suv); package not set; add-ons none.)"
    )


def test_an_earlier_quote_note_keeps_the_name_it_was_written_with():
    """The input only grows, so the cached conversation stays valid."""
    call = Call()
    call.turn([SetVehicleClass("suv", "Grand Cherokee")], caller_text=JEEP)
    call.ask("No, it's a Wagoneer.")
    before = quote_notes(render(call.session.view, VIEW))
    call.answer([SetVehicleClass("suv", "Wagoneer")])
    after = quote_notes(messages(call))
    assert after[: len(before)] == before
    assert '"Grand Cherokee"' in before[-1]
    assert '"Wagoneer"' in after[-1]


def test_every_other_note_names_the_vehicle_class_by_its_label_alone():
    call = Call()
    call.turn([SetVehicleClass("suv", "Grand Cherokee")], caller_text=JEEP)
    call.turn([SetPackage("exterior")])
    call.turn([])
    call.turn([])
    call.turn([Confirm(call.session.version)], caller_text="Yes.")
    others = [note for note in notes(messages(call)) if not note.startswith("(The quote now")]
    assert any("You read the quote back" in note for note in others)
    assert any("SUV (id suv)" in note for note in others)
    assert not any("Cherokee" in note for note in others)


# --- a change of the name alone ----------------------------------------------------------


def test_the_note_for_a_change_of_the_name_alone_says_what_they_heard_and_no_more():
    """After a read-back of a package and an add-on, "Got it, your Wagoneer."
    says nothing of what the quote holds, and neither does its note."""
    call = Call()
    version = call.read_back()
    call.turn([SetVehicleClass("suv", "Wagoneer")], caller_text="No, it's a Wagoneer.")
    assert call.session.version == version
    rendered = messages(call)
    assert NAME_ACKNOWLEDGED_NOTE == "You told them you had their vehicle as they said it."
    assert notes(rendered).count(f"({NAME_ACKNOWLEDGED_NOTE})") == 1
    assert not any("You told them what their quote holds" in note for note in notes(rendered)[-4:])
    # The name is in the quote note that follows, and in no other note.
    assert '"Wagoneer"' in quote_notes(rendered)[-1]
    others = [note for note in notes(rendered) if not note.startswith("(The quote now")]
    assert not any("Wagoneer" in note for note in others)


# --- what the model is told to send ------------------------------------------------------


def test_the_system_prompt_says_what_to_pass_as_the_name():
    prompt = " ".join(system_prompt(VIEW).split())
    assert (
        "When they say the year, make or model of their vehicle, pass it to "
        "set_vehicle_class as spoken_name: the year, make and model only, in the words "
        'they used, and no other word, such as "my" or whose it is.'
    ) in prompt
    assert "A tool result says when a name was not used: a name must be words they said." in prompt
    # The rule against setting a part again must not keep a later name back.
    assert "never set again a part the quote already holds as they want it" in prompt
    assert (
        "Do this when the quote already has that vehicle class too: when they give or "
        "correct the year, make or model later, call set_vehicle_class again with the same "
        "id and the name."
    ) in prompt
    assert not is_money_shaped(prompt)
