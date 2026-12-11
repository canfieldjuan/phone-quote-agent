"""Contract 6.3 and 6.4: the model's input, rendered from the model view.

Views come from a real call session driven through whole turns, so the
renderer is tested on what the session records, in the order it records it.
Evidence 5 (h) is the unnamed-outcome case."""

import json
from pathlib import Path

import pytest

from phone_quote_agent.amounts import amount_words
from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.menu import parse_menu
from phone_quote_agent.model_input import (
    FIXED_LINE_NOTES,
    UNNAMED_CALL_NOTE,
    render,
    system_prompt,
)
from phone_quote_agent.model_tools import TOOLS
from phone_quote_agent.model_view import (
    CallerSpeech,
    FixedLineSpoken,
    ModelReply,
    ProposalName,
    ProposalOutcome,
    Reason,
    RecordedProposal,
    menu_view,
)
from phone_quote_agent.money_shape import is_money_shaped
from phone_quote_agent.opening import OPENING_LINE
from phone_quote_agent.session import (
    AddAddOn,
    CallSession,
    Confirm,
    DeclineOffMenu,
    RequestModel,
    Say,
    SayPrice,
    SetPackage,
    SetVehicleClass,
    SpeechKind,
    State,
    Timing,
)

MENU_PATH = Path(__file__).resolve().parent.parent / "config" / "menu.json"


class Call:
    """A real call session, driven turn by turn; every line it says is heard."""

    def __init__(self, menu):
        self.session = CallSession("CA-test", menu, FIXED_LINES, Timing(reply_deadline_seconds=4))
        self.session.start()
        self.hear(OPENING_LINE)

    def hear(self, text):
        """The line plays in full; each line sent after it is heard in turn."""
        self._heard(self.session.on_tokens_played(text))
        self._heard(self.session.on_agent_speaking_off())

    def _heard(self, effects):
        for effect in effects:
            if isinstance(effect, Say):
                self.hear(effect.text)

    def ask(self, caller_text):
        """The caller speaks; returns the model request it causes."""
        effects = self.session.on_prompt(caller_text, last=True)
        [request] = [e for e in effects if isinstance(e, RequestModel)]
        return request

    def turn(self, caller_text, proposals, reply=None):
        request = self.ask(caller_text)
        self._heard(self.session.on_model_result(request.turn, request.attempt, proposals, reply))
        return request

    def messages(self):
        return render(self.session.view)


@pytest.fixture
def call(menu):
    return Call(menu)


def _blocks(messages, kind):
    return [b for m in messages for b in m["content"] if b["type"] == kind]


def _texts(message):
    return [b["text"] for b in message["content"] if b["type"] == "text"]


def assert_well_formed(messages):
    """The Messages API shape: user first and last, roles alternating, and each
    tool call answered at the start of the next message, once."""
    assert messages[0]["role"] == "user" and messages[-1]["role"] == "user"
    for before, after in zip(messages, messages[1:], strict=False):
        assert before["role"] != after["role"]
    ids = [b["id"] for b in _blocks(messages, "tool_use")]
    assert len(ids) == len(set(ids))
    for position, message in enumerate(messages):
        calls = [b["id"] for b in message["content"] if b["type"] == "tool_use"]
        if not calls:
            continue
        assert message["role"] == "assistant"
        answer = messages[position + 1]["content"]
        results = [b["tool_use_id"] for b in answer[: len(calls)] if b["type"] == "tool_result"]
        assert results == calls
    assert len(_blocks(messages, "tool_result")) == len(ids)
    for block in (b for m in messages for b in m["content"]):
        assert block["type"] != "text" or block["text"]


# --- the system prompt ---------------------------------------------------------------


def test_the_system_prompt_lists_the_menu_and_no_price(menu):
    prompt = system_prompt(menu_view(menu))
    for item in (*menu.vehicle_classes, *menu.packages, *menu.add_ons):
        assert f"- {item.id}: {item.label}. {item.description}" in prompt
    assert not is_money_shaped(prompt)
    assert not any(ch.isdigit() for ch in prompt)


def test_the_system_prompt_does_not_change_with_the_prices(menu):
    data = json.loads(MENU_PATH.read_text(encoding="utf-8"))
    for group in ("base_price_cents", "add_on_price_cents"):
        data[group] = {k: {k2: c * 3 for k2, c in row.items()} for k, row in data[group].items()}
    assert system_prompt(menu_view(parse_menu(json.dumps(data)))) == system_prompt(menu_view(menu))


def test_the_system_prompt_carries_the_rule_on_amounts_the_caller_states(menu):
    """6.3: the model is instructed never to agree with, deny or repeat an
    amount a caller says; it uses say_price or lets the read-back speak."""
    prompt = " ".join(system_prompt(menu_view(menu)).split())
    assert "Never state, estimate, agree with, deny or repeat a price" in prompt
    assert "including an amount the caller says" in prompt
    assert "call say_price" in prompt


def test_a_menu_with_no_add_ons_says_so(menu):
    data = json.loads(MENU_PATH.read_text(encoding="utf-8"))
    data.update(add_ons=[], add_on_price_cents={})
    assert "Add-ons:\n- none" in system_prompt(menu_view(parse_menu(json.dumps(data))))


# --- rendering a call ----------------------------------------------------------------


def test_the_first_request_is_the_opening_note_and_the_caller(call):
    call.ask("Hi, an SUV please.")
    assert call.messages() == [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": f"({FIXED_LINE_NOTES['opening']})"},
                {"type": "text", "text": "Caller: Hi, an SUV please."},
            ],
        }
    ]


def test_a_response_is_one_assistant_message_and_its_results_open_the_next(call):
    call.turn("An SUV, full detail.", [SetVehicleClass("suv"), SetPackage("full")], "Got it.")
    call.ask("Yes, that's right.")
    messages = call.messages()
    assert_well_formed(messages)
    assert messages[1] == {
        "role": "assistant",
        "content": [
            {"type": "text", "text": "Got it."},
            {"type": "tool_use", "id": "turn1_call0", "name": "set_vehicle_class",
             "input": {"id": "suv"}},
            {"type": "tool_use", "id": "turn1_call1", "name": "set_package",
             "input": {"id": "full"}},
        ],
    }  # fmt: skip
    assert messages[2]["content"][:2] == [
        {"type": "tool_result", "tool_use_id": "turn1_call0", "content": "accepted: changed"},
        {"type": "tool_result", "tool_use_id": "turn1_call1", "content": "accepted: changed"},
    ]
    # Then what the session said after the response, then the caller.
    assert _texts(messages[2]) == [
        "(The agent read the quote back to the caller as version 2 and asked them to confirm it.)",
        "Caller: Yes, that's right.",
    ]


def test_a_rejected_proposal_returns_as_a_tool_error_with_its_reason(call):
    call.turn("A boat.", [SetVehicleClass("boat"), SayPrice("sedan")])
    call.ask("Okay.")
    messages = call.messages()
    assert_well_formed(messages)
    assert [b["input"] for b in _blocks(messages, "tool_use")] == [{}, {"item": "sedan"}]
    assert _blocks(messages, "tool_result") == [
        {"type": "tool_result", "tool_use_id": "turn1_call0", "content": Reason.NOT_IN_MENU.value,
         "is_error": True},
        {"type": "tool_result", "tool_use_id": "turn1_call1",
         "content": Reason.NOT_PRICED_ITEM.value, "is_error": True},
    ]  # fmt: skip


def test_each_tool_call_carries_its_recorded_argument_under_the_tools_own_name(call):
    call.turn("An SUV.", [SetVehicleClass("suv")])
    call.turn("Full, with pet hair. What's clay bar?", [
        SetPackage("full"), AddAddOn("pet_hair"), SayPrice("clay_wax")
    ])  # fmt: skip
    call.turn("Yes.", [Confirm(call.session.version)])
    call.ask("Thanks.")
    messages = call.messages()
    assert_well_formed(messages)
    arguments = {t.name.value: t.argument for t in TOOLS}
    calls = _blocks(messages, "tool_use")
    assert [(b["name"], b["input"]) for b in calls] == [
        ("set_vehicle_class", {"id": "suv"}),
        ("set_package", {"id": "full"}),
        ("add_add_on", {"id": "pet_hair"}),
        ("say_price", {"item": "clay_wax"}),
        ("confirm", {"version": 3}),
    ]
    for block in calls:
        assert list(block["input"]) == [arguments[block["name"]]]
    assert _blocks(messages, "tool_result")[-1]["content"] == f"accepted: {Reason.CONFIRMED.value}"


def test_a_reply_with_no_proposals_is_an_assistant_text_message(call):
    call.turn("What do you do?", [], "We detail cars at your home.")
    call.ask("Nice.")
    messages = call.messages()
    assert_well_formed(messages)
    assert messages[1] == {
        "role": "assistant",
        "content": [{"type": "text", "text": "We detail cars at your home."}],
    }


def test_the_notes_for_what_the_session_said_name_ids_and_versions_only(call):
    call.turn("How much is pet hair?", [SayPrice("pet_hair")])
    call.turn("A van.", [SetVehicleClass("van"), SayPrice("pet_hair")])
    call.turn("Do you do boats?", [DeclineOffMenu()])
    call.turn("So it's cheap?", [], "That is 40 dollars. Anything else?")
    call.ask("No.")
    texts = [t for m in call.messages() if m["role"] == "user" for t in _texts(m)]
    assert f"({FIXED_LINE_NOTES['ask_vehicle']})" in texts
    assert "(The agent told the caller the price of pet_hair for van.)" in texts
    assert f"({FIXED_LINE_NOTES['off_menu']})" in texts
    assert f"({FIXED_LINE_NOTES['neutral']})" in texts
    # The held-back sentence is nowhere; the kept one is the model's own reply.
    assistant = [t for m in call.messages() if m["role"] == "assistant" for t in _texts(m)]
    assert assistant == ["Anything else?"]


def test_a_rendered_call_shows_the_model_no_amount(call, menu):
    call.turn("An SUV.", [SetVehicleClass("suv"), SayPrice("pet_hair")])
    call.turn("Full detail, pet hair.", [SetPackage("full"), AddAddOn("pet_hair")])
    call.turn("Yes.", [Confirm(call.session.version)], "Great.")
    call.ask("Thanks.")
    spoken = {amount_words(c) for c in menu.base_price_cents.values()} | {
        amount_words(c) for c in menu.add_on_price_cents.values()
    }
    for message in call.messages():
        for block in message["content"]:
            text = block.get("text") or block.get("content") or json.dumps(block.get("input"))
            if text.startswith("Caller: "):
                continue  # the caller's own words (I9)
            assert not is_money_shaped(text), text
            assert not any(words in text for words in spoken), text


def test_attempt_two_sees_the_one_moment_note_after_the_caller(call):
    first = call.ask("An SUV.")
    call.session.on_model_failure(first.turn, first.attempt)
    messages = call.messages()
    assert _texts(messages[-1])[-2:] == ["Caller: An SUV.", f"({FIXED_LINE_NOTES['one_moment']})"]


def test_words_of_an_abandoned_turn_stay_and_the_next_turn_follows_them(call):
    call.ask("An SUV.")
    call.session.on_interrupt()
    call.ask("No, a truck.")
    [message] = call.messages()
    assert _texts(message)[-2:] == ["Caller: An SUV.", "Caller: No, a truck."]


def test_a_confirm_for_a_version_not_read_shows_no_version(call):
    """A version past the call's is not one of its versions (6.3), so the
    call is shown with no argument, answered by its error."""
    call.turn("An SUV.", [SetVehicleClass("suv"), Confirm(99)])
    call.ask("Okay.")
    messages = call.messages()
    assert_well_formed(messages)
    confirm = _blocks(messages, "tool_use")[1]
    assert (confirm["name"], confirm["input"]) == ("confirm", {})
    assert _blocks(messages, "tool_result")[1]["is_error"] is True


def flat(messages):
    return [(m["role"], json.dumps(b, sort_keys=True)) for m in messages for b in m["content"]]


def test_each_request_extends_the_one_before_it(call):
    """The view only grows, and a turn's response is recorded before the next
    request (an interrupt drops queued speech), so each rendered request is a
    prefix of the next, block by block: what prompt caching reuses."""
    first = call.ask("Hi, how much is a wash?")
    call._heard(call.session.on_model_failure(first.turn, first.attempt))
    rendered = [call.messages()]
    for text, proposals, reply in [
        (None, [SayPrice("exterior"), SetVehicleClass("suv")], "Sure."),
        ("A boat?", [DeclineOffMenu(), object()], None),
        ("Full detail, pet hair.", [SetPackage("full"), AddAddOn("pet_hair")], "Got it."),
        ("Yes.", [Confirm(3)], "Great."),
    ]:
        if text is None:  # the retry's answer
            turn, attempt = call.session.turn, 2
        else:
            request = call.ask(text)
            turn, attempt = request.turn, request.attempt
            rendered.append(call.messages())
        call._heard(call.session.on_model_result(turn, attempt, proposals, reply))
    call.ask("Thanks.")
    rendered.append(call.messages())
    assert len(rendered) == 5
    assert call.session.state is State.CONFIRMED
    results = [b["content"] for b in _blocks(rendered[-1], "tool_result")]
    assert results[-1] == f"accepted: {Reason.CONFIRMED.value}"
    for before, after in zip(rendered, rendered[1:], strict=False):
        assert_well_formed(after)
        assert flat(after)[: len(flat(before))] == flat(before)
    assert render(call.session.view) == render(list(call.session.view))


def test_a_reply_dropped_by_an_interrupt_is_never_shown(call):
    """Speech still queued when the caller interrupts is dropped, so its reply
    never enters the view and the earlier render stays a prefix."""
    request = call.ask("An SUV.")
    call.session.on_model_failure(request.turn, request.attempt)  # one-moment line playing
    call.session.on_model_result(request.turn, 2, [SetVehicleClass("suv")], "Okay, an SUV.")
    call.session.on_interrupt()
    call.ask("Actually a truck.")
    messages = call.messages()
    assert_well_formed(messages)
    texts = [t for m in messages for t in _texts(m)]
    assert "Okay, an SUV." not in texts
    assert [m["role"] for m in messages] == ["user", "assistant", "user"]


# --- evidence 5 (h): an outcome with no recorded name --------------------------------


def test_an_unnamed_outcome_has_no_tool_call_and_one_line_after_the_results(call):
    call.turn("An SUV.", [SetVehicleClass("suv"), object(), SetPackage("full")], "Sure.")
    call.ask("Okay.")
    messages = call.messages()
    assert_well_formed(messages)
    assert [b["id"] for b in _blocks(messages, "tool_use")] == ["turn1_call0", "turn1_call2"]
    line = UNNAMED_CALL_NOTE.format(Reason.UNKNOWN_PROPOSAL.value)
    texts = [t for m in messages for t in _texts(m)]
    assert texts.count(line) == 1
    answer = messages[2]["content"]
    assert [b["type"] for b in answer[:3]] == ["tool_result", "tool_result", "text"]
    assert answer[2]["text"] == line


def test_a_response_of_only_unnamed_calls_adds_no_assistant_message():
    """Rendered from the view alone: no tool call, no reply, one line each."""
    view = [
        FixedLineSpoken("opening"),
        CallerSpeech(1, "Hi."),
        ProposalOutcome(1, 0, RecordedProposal(None, None), False, Reason.UNKNOWN_PROPOSAL),
        ProposalOutcome(1, 1, RecordedProposal(None, None), False, Reason.HANDING_OFF),
        CallerSpeech(2, "Hello?"),
    ]
    [message] = render(view)
    assert message["role"] == "user"
    assert _texts(message)[2:4] == [
        UNNAMED_CALL_NOTE.format(Reason.UNKNOWN_PROPOSAL.value),
        UNNAMED_CALL_NOTE.format(Reason.HANDING_OFF.value),
    ]
    assert not _blocks([message], "tool_use") and not _blocks([message], "tool_result")


# --- the view's other shapes ---------------------------------------------------------


def test_every_fixed_line_marker_has_a_note():
    markers = {
        kind.value
        for kind in SpeechKind
        if kind not in (SpeechKind.READ_BACK, SpeechKind.MODEL_REPLY, SpeechKind.PRICE)
    }
    assert set(FIXED_LINE_NOTES) == markers
    for note in FIXED_LINE_NOTES.values():
        assert not is_money_shaped(note) and not any(ch.isdigit() for ch in note)


def test_a_view_that_ends_with_the_models_own_turn_is_refused():
    view = [FixedLineSpoken("opening"), CallerSpeech(1, "Hi."), ModelReply(1, "Hello.")]
    with pytest.raises(ValueError):
        render(view)


def test_outcomes_render_in_proposal_order_whatever_their_order_in_the_view():
    view = [
        CallerSpeech(1, "Hi."),
        ProposalOutcome(
            1, 1, RecordedProposal(ProposalName.SET_PACKAGE, "full"), True, Reason.CHANGED
        ),
        ProposalOutcome(
            1, 0, RecordedProposal(ProposalName.SET_VEHICLE_CLASS, "suv"), True, Reason.CHANGED
        ),
        CallerSpeech(2, "Yes."),
    ]
    messages = render(view)
    assert_well_formed(messages)
    assert [b["id"] for b in _blocks(messages, "tool_use")] == ["turn1_call0", "turn1_call1"]
