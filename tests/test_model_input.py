"""Contract 6.3 and 6.4: the model's input, rendered from the model view.

Views come from a real call session driven through whole turns, so the
renderer is tested on what the session records, in the order it records it.
Evidence 5 (h) is the unnamed-outcome case."""

import json
import re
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
    AddOnsOffered,
    CallerSpeech,
    ChangeAcknowledged,
    CurrentQuote,
    FixedLineSpoken,
    ModelReply,
    PriceLineSpoken,
    ProposalName,
    ProposalOutcome,
    Reason,
    RecordedProposal,
    SelectionView,
    menu_view,
)
from phone_quote_agent.money_shape import is_money_shaped
from phone_quote_agent.opening import opening_line
from phone_quote_agent.pricing import item_price, quote
from phone_quote_agent.quote_form import Selection
from phone_quote_agent.session import (
    OWN_EVENT_KINDS,
    AddAddOn,
    CallSession,
    Confirm,
    DeclineOffMenu,
    RemoveAddOn,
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
EMPTY_QUOTE = "(The quote now holds: vehicle class not set; package not set; add-ons none.)"


class Call:
    """A real call session, driven turn by turn; every line it says is heard."""

    def __init__(self, menu):
        self.menu_view = menu_view(menu)
        self.sent = []
        self.session = CallSession("CA-test", menu, FIXED_LINES, Timing(reply_deadline_seconds=4))
        self.session.start()
        self.hear(opening_line(menu.business_name))

    def hear(self, text):
        """The line plays in full; each line sent after it is heard in turn."""
        self._heard(self.session.on_tokens_played(text))
        self._heard(self.session.on_agent_speaking_off())

    def _heard(self, effects):
        for effect in effects:
            if isinstance(effect, Say):
                self.sent.append(effect)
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
        return render(self.session.view, self.menu_view)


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

# Hand-copied from 6.3, "Whose phone", and 6.7, with the sample menu's name.
OPENING_NOTE = (
    "You greeted them on behalf of Curbside Shine Mobile Detailing, told them the "
    "business is closed right now and that you are its automated after-hours assistant "
    "and can give them a quote, and asked how you can help."
)


def test_the_system_prompt_names_the_business_and_says_whose_phone(menu):
    # 18 (b)
    prompt = " ".join(system_prompt(menu_view(menu)).split())
    for sentence in (
        "You answer the phone for Curbside Shine Mobile Detailing, a mobile auto detailing "
        "business, while it is closed, as its automated after-hours assistant.",
        "You know nothing about the business beyond the menu and these instructions.",
        "Someone has called the business, and you are talking with them.",
        "If they ask about anything else, such as opening hours, where the business works, "
        "or when someone can come out, say that you cannot help with that on this call and "
        "offer to help with a quote.",
        "Never state such a fact.",
        "Such a question asks for neither a service nor a price, so answer it in your reply "
        "and do not call decline_off_menu for it. A request for a service, a vehicle or a "
        "discount the menu does not list is different: call decline_off_menu for it.",
    ):
        assert sentence in prompt, sentence


def test_the_system_prompt_says_the_price_and_the_extras_are_said_for_the_model(menu):
    # 6.3, "The system prompt" (revision 33): the price is said for the model
    # and then the extras are offered for it; it offers none itself; an add-on
    # is added only after its price is heard. The sentences revision 33
    # removes are gone.
    prompt = " ".join(system_prompt(menu_view(menu)).split())
    for sentence in (
        "When the quote first has a vehicle class and a package, its price is said for "
        "you, and then the extras that go with that package are offered for you.",
        "Do not offer an add-on yourself.",
        "Record an add-on they choose with add_add_on; what follows is said for you.",
        "An add-on is added only after they have heard its price: when a tool result says "
        "they were told its price first and nothing was added, wait for their answer, and "
        "call add_add_on again if they say yes.",
        "Call confirm for nothing else: never for a yes to a question about an add-on, to "
        "did_you_mean, or to a question of your own.",
    ):
        assert sentence in prompt, sentence
    for removed in (
        "the add-on question is asked for you",
        "ask them nothing in that reply",
        "two questions at once",
        "No problem, no add-ons then.",
        "a short acknowledgment that asks nothing",
        "call say_price for each add-on.",
        "the read-back is said for you on its own",
    ):
        assert removed not in prompt, removed


def test_the_system_prompt_says_no_person_can_be_reached(menu):
    # 6.6, part B of revision 32 (item 31 (h)): no person can be reached, the
    # model offers none, and a caller who asks is told no one is available.
    prompt = " ".join(system_prompt(menu_view(menu)).split())
    assert (
        "No person can be reached on this call: never offer one, a transfer or a call "
        "back. If they ask for a person, call request_handoff with caller_asked, and they "
        "are told that no one is available. If you cannot make progress with them, call "
        "request_handoff with cannot_understand."
    ) in prompt
    assert "Hand the call" not in prompt and "person can help" not in prompt


def test_the_system_prompt_holds_the_rules_on_tool_calls_and_replies(menu):
    # 21 (b): each rule of 6.3, "Tool calls, and replies before a line said for
    # the model", and no sentence on the model's own tool calls giving the
    # quote a vehicle class and a package.
    prompt = " ".join(system_prompt(menu_view(menu)).split())
    for sentence in (
        "Call a tool only for what they have just asked for: never set again a part the "
        "quote already holds as they want it, and never add an add-on they did not ask for.",
        "Do not offer an add-on yourself.",
        "Never tell them what will be said for you next, such as that the quote is "
        "complete or that you will read the quote back.",
        "When the quote has no vehicle class yet and your reply asks them something, ask "
        "what vehicle they have.",
        "Acknowledge a change by saying what you did or will do, such as \"I've removed the "
        'add-ons."',
    ):
        assert sentence in prompt, sentence
    assert not re.search(r"tool calls? give", prompt, re.IGNORECASE)


def test_the_system_prompt_says_how_a_price_answer_sounds(menu):
    # 20 (a): the rules of 6.3, "How a price answer sounds", and no sentence
    # that tells the model it does not know prices.
    prompt = " ".join(system_prompt(menu_view(menu)).split())
    for sentence in (
        "When they ask what something costs, call say_price, and the price is said "
        "for you, in your voice, right after your reply.",
        "Never say that you cannot give a price, do not know one, or have to look one up or "
        'check it: write no reply beside say_price, or only a short lead-in such as "Sure."',
        "When they ask the prices of several items, call say_price for each of them.",
        "When they ask to hear about the extras that were just offered, call say_price "
        "for each add-on that offer named, which its note lists, and for no other.",
        "Prices and the read-back are said for you when they are due.",
        "When you cannot tell which item they mean, ask.",
        # Unchanged, beside it (I1, I9).
        "Never state, estimate, agree with, deny or repeat a price or an amount of money, "
        "including an amount they say.",
    ):
        assert sentence in prompt, sentence
    assert not re.search(r"\byou (do not|don't|cannot|can't) know\b", prompt, re.IGNORECASE)


def test_the_system_prompt_says_how_to_answer_what_an_item_includes(menu):
    # 6.3 (revision 34): from the menu's description, in the model's own
    # words, stating no price. There is no tool that reads a description out.
    prompt = " ".join(system_prompt(menu_view(menu)).split())
    assert (
        "When they ask what a package or an add-on includes or does, answer in your reply "
        "from its description in the menu, in your own words, and state no price."
    ) in prompt
    # Every description it may answer from is in the prompt, word for word.
    for item in (*menu.packages, *menu.add_ons):
        assert f"- {item.id}: {item.label}. {item.description}" in prompt
    assert not is_money_shaped(prompt)


def test_the_opening_note_says_what_the_opening_line_says(menu):
    # 18 (b), 6.3: the name, closed now, the automated after-hours assistant
    # who can give a quote, and the open question, with the model as speaker.
    [message] = render([FixedLineSpoken("opening"), CallerSpeech(1, "Hi.")], menu_view(menu))
    assert _texts(message)[0] == f"({OPENING_NOTE})"


@pytest.mark.parametrize(
    "other", ["Northside Auto Spa", "Shine {Mobile} Detailing"], ids=["plain", "braces"]
)
def test_another_business_name_changes_the_prompt_and_opening_together_and_nothing_else(
    raw_menu, menu, other
):
    # 18 (b): the name is the only difference, in the prompt, the opening
    # line and its note. Braces in a name are text.
    name = menu.business_name
    raw_menu["business_name"] = other
    renamed = parse_menu(json.dumps(raw_menu))

    def note(m):
        [message] = render([FixedLineSpoken("opening"), CallerSpeech(1, "Hi.")], menu_view(m))
        return _texts(message)[0]

    for text_of in (
        lambda m: system_prompt(menu_view(m)),
        lambda m: opening_line(m.business_name),
        note,
    ):
        before, after = text_of(menu), text_of(renamed)
        assert before.count(name) == 1 and other not in before
        assert after == before.replace(name, other)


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
    assert "including an amount they say" in prompt
    assert "call say_price" in prompt


def test_a_menu_with_no_add_ons_says_so(menu):
    data = json.loads(MENU_PATH.read_text(encoding="utf-8"))
    no_offers = {package: [] for package in data["add_on_offers"]}
    data.update(add_ons=[], add_on_price_cents={}, add_on_offers=no_offers)
    assert "Add-ons:\n- none" in system_prompt(menu_view(parse_menu(json.dumps(data))))


# --- rendering a call ----------------------------------------------------------------


def test_the_first_request_is_the_opening_note_and_the_caller(call):
    call.ask("Hi, an SUV please.")
    assert call.messages() == [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": f"({OPENING_NOTE})"},
                {"type": "text", "text": EMPTY_QUOTE},
                {"type": "text", "text": "Caller: Hi, an SUV please."},
            ],
        }
    ]


def test_a_response_is_one_assistant_message_and_its_results_open_the_next(call):
    call.turn("An SUV, full detail.", [SetVehicleClass("suv"), SetPackage("full")], "Got it.")
    call.ask("Yes, that's right.")
    messages = call.messages()
    assert_well_formed(messages)
    # The response completed the quote, so its reply text was not spoken and is
    # not in the model's input (6.3, order of speech).
    assert messages[1] == {
        "role": "assistant",
        "content": [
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
    # Then what the session said after the response, the current quote, then the
    # caller. The quote is complete for the first time, so the price line
    # takes the read-back's place (6.2 rule 2).
    assert _texts(messages[2]) == [
        "(You told them what their quote costs so far: the package full detail (id full) for "
        "the vehicle class SUV (id suv), and asked how that sounds.)",
        "(The quote now holds: vehicle class SUV (id suv); package full detail (id full); "
        "add-ons none.)",
        "Caller: Yes, that's right.",
    ]


def test_spoken_reply_text_comes_before_the_tool_calls_of_its_response(call):
    # The response changes nothing, so its reply text is spoken (item 28 (e)).
    call.turn("An SUV.", [SetVehicleClass("suv")])
    call.turn("How much is the full detail?", [SayPrice("full")], "Sure.")
    call.ask("The full detail.")
    messages = call.messages()
    assert_well_formed(messages)
    assert [m for m in messages if m["role"] == "assistant"][1] == {
        "role": "assistant",
        "content": [
            {"type": "text", "text": "Sure."},
            {"type": "tool_use", "id": "turn2_call0", "name": "say_price",
             "input": {"item": "full"}},
        ],
    }  # fmt: skip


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
    call.turn("Okay.", [])  # the price line's answer (6.2 rule 2)
    call.turn("No, that's all.", [])  # the add-on question's answer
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
    assert "(You told them the price of pet_hair for van.)" in texts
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
    assert _texts(message)[-3:] == ["Caller: An SUV.", EMPTY_QUOTE, "Caller: No, a truck."]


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
        ("Okay.", [], None),  # the price line's answer (6.2 rule 2)
        ("No, that's all.", [], None),  # the add-on question's answer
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
    assert len(rendered) == 7
    assert call.session.state is State.CONFIRMED
    results = [b["content"] for b in _blocks(rendered[-1], "tool_result")]
    assert results[-1] == f"accepted: {Reason.CONFIRMED.value}"
    for before, after in zip(rendered, rendered[1:], strict=False):
        assert_well_formed(after)
        assert flat(after)[: len(flat(before))] == flat(before)
    assert call.messages() == render(list(call.session.view), call.menu_view)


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


# --- evidence 5 (l): the current quote ----------------------------------------------

SUV_FULL = (
    "vehicle class SUV (id suv); package full detail (id full); "
    "add-ons pet hair removal (id pet_hair), odor treatment (id odor_treatment)"
)
READ_SUV = f"(You read the quote back to them as version 4: {SUV_FULL}. "
READ_SUV += "You asked them to confirm it.)"


def test_the_current_quote_comes_before_each_caller_turn_and_a_change_shows_in_the_next(call, menu):
    """(l): the caller changes the vehicle class after a read-back."""
    turns = [
        ("Hi, I need a quote.", [SetVehicleClass("suv")], None),
        # Added out of menu order, with a price answer, so the call produces amounts.
        ("Full detail, odor treatment and pet hair. What's odor treatment?",
         [SetPackage("full"), AddAddOn("odor_treatment"), AddAddOn("pet_hair"),
          SayPrice("odor_treatment")], None),
        ("Sounds good.", [], None),  # the price line's answer (6.2 rule 2)
        ("No, that's all.", [], None),  # the add-on question's answer
        ("Actually it's a pickup truck.", [SetVehicleClass("truck")], None),
        ("Yes, that's right.", [Confirm(5)], "Great."),
    ]  # fmt: skip
    selections, rendered = [], []
    for text, proposals, reply in turns:
        selections.append(call.session.selection)
        request = call.ask(text)
        rendered.append(call.messages())  # the request as sent
        call._heard(call.session.on_model_result(request.turn, request.attempt, proposals, reply))
    assert call.session.state is State.CONFIRMED

    # One current quote just before each caller speech event, equal to the
    # selection then, and nowhere else.
    view = call.session.view
    callers = [i for i, e in enumerate(view) if isinstance(e, CallerSpeech)]
    assert [i - 1 for i in callers] == [
        i for i, e in enumerate(view) if isinstance(e, CurrentQuote)
    ]
    order = [item.id for item in menu.add_ons]
    assert [view[i - 1].selection for i in callers] == [
        SelectionView(s.vehicle_class, s.package, tuple(a for a in order if a in s.add_ons))
        for s in selections
    ]

    notes = [
        "(The quote now holds: vehicle class not set; package not set; add-ons none.)",
        "(The quote now holds: vehicle class SUV (id suv); package not set; add-ons none.)",
        f"(The quote now holds: {SUV_FULL}.)",
        f"(The quote now holds: {SUV_FULL}.)",
        f"(The quote now holds: {SUV_FULL}.)",
        "(The quote now holds: vehicle class pickup truck (id truck); package full detail "
        "(id full); add-ons pet hair removal (id pet_hair), odor treatment (id odor_treatment).)",
    ]
    for messages, note, (text, _, _) in zip(rendered, notes, turns, strict=True):
        assert_well_formed(messages)
        assert _texts(messages[-1])[-2:] == [note, f"Caller: {text}"]
    for before, after in zip(rendered, rendered[1:], strict=False):
        assert flat(after)[: len(flat(before))] == flat(before)

    # The read-back of the SUV still says what was read once the truck is on the quote.
    texts = [t for m in rendered[-1] if m["role"] == "user" for t in _texts(m)]
    assert READ_SUV in texts
    assert texts.index(READ_SUV) < texts.index(notes[-1])
    assert any("version 5: vehicle class pickup truck (id truck)" in t for t in texts)

    # No amount the price functions produced in this call reaches the model.
    produced = {item_price("odor_treatment", "suv", menu)}
    for chosen in (
        Selection("suv", "full", frozenset({"pet_hair", "odor_treatment"})),
        Selection("truck", "full", frozenset({"pet_hair", "odor_treatment"})),
    ):
        priced = quote(chosen, menu)
        produced |= {line.cents for line in priced.lines} | {priced.total_cents}  # fmt: skip
    # The price answer, the price line, the add-on question and two read-backs.
    money_kinds = (
        SpeechKind.READ_BACK,
        SpeechKind.PRICE,
        SpeechKind.PRICE_LINE,
        SpeechKind.ASK_ADD_ONS,
    )
    said = [s.text for s in call.sent if s.kind in money_kinds]
    assert len(said) == 5
    words = {amount_words(cents) for cents in produced}
    assert all(any(w in text for w in words) for text in said)
    for messages in rendered:
        for block in (b for m in messages for b in m["content"]):
            text = block.get("text") or block.get("content") or json.dumps(block.get("input"))
            if text.startswith("Caller: "):
                continue
            assert not is_money_shaped(text) and not any(w in text for w in words), text


def test_the_system_prompt_says_what_the_note_before_the_caller_is(menu):
    prompt = " ".join(system_prompt(menu_view(menu)).split())
    assert (
        "The note just before their words says what the quote holds now, and only "
        "your tool calls change the quote." in prompt
    )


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


def test_a_response_of_only_unnamed_calls_adds_no_assistant_message(menu):
    """Rendered from the view alone: no tool call, no reply, one line each."""
    view = [
        FixedLineSpoken("opening"),
        CallerSpeech(1, "Hi."),
        ProposalOutcome(1, 0, RecordedProposal(None, None), False, Reason.UNKNOWN_PROPOSAL),
        ProposalOutcome(1, 1, RecordedProposal(None, None), False, Reason.HANDING_OFF),
        CallerSpeech(2, "Hello?"),
    ]
    [message] = render(view, menu_view(menu))
    assert message["role"] == "user"
    assert _texts(message)[2:4] == [
        UNNAMED_CALL_NOTE.format(Reason.UNKNOWN_PROPOSAL.value),
        UNNAMED_CALL_NOTE.format(Reason.HANDING_OFF.value),
    ]
    assert not _blocks([message], "tool_use") and not _blocks([message], "tool_result")


# --- the view's other shapes ---------------------------------------------------------


def test_the_price_lines_note_names_everything_the_quote_holds_and_no_amount(call):
    # 32 (b): the session's event for the price line it sent, as the model
    # reads it. Each item is named by label and menu id, add-ons in menu order.
    call.turn("A sedan, full detail, odor treatment and clay bar.", [
        SetVehicleClass("sedan"), SetPackage("full"), AddAddOn("odor_treatment"),
        AddAddOn("clay_wax"),
    ])  # fmt: skip
    call.ask("Okay.")
    note = (
        "(You told them what their quote costs so far: the package full detail (id full) for "
        "the vehicle class sedan (id sedan), with the add-on clay bar and wax (id clay_wax), "
        "the add-on odor treatment (id odor_treatment), and asked how that sounds.)"
    )
    assert note in _texts(call.messages()[-1])
    assert not is_money_shaped(note) and not any(ch.isdigit() for ch in note)


def test_the_add_on_questions_note_names_each_add_on_offered_and_no_amount(call):
    # 19 (d) and 32 (b): what was offered is named by label and menu id, in the
    # order of the offer list, and the add-on held is not among them.
    call.turn("A sedan, full detail, clay bar.", [
        SetVehicleClass("sedan"), SetPackage("full"), AddAddOn("clay_wax")
    ])  # fmt: skip
    call.turn("Okay.", [])
    call.ask("No thanks.")
    note = (
        "(You told them about the add-ons pet hair removal (id pet_hair), odor treatment (id "
        "odor_treatment), and asked whether they would like to hear about any of them or keep "
        "their quote as it is.)"
    )
    assert note in _texts(call.messages()[-1])
    assert not is_money_shaped(note) and not any(ch.isdigit() for ch in note)


def test_the_add_on_price_lines_note_names_the_add_on_and_says_it_is_not_added(call):
    # 6.3 (revision 33): the model is told what it asked, by label and menu
    # id, with no amount, and that nothing was added.
    call.turn("An SUV, exterior detail.", [SetVehicleClass("suv"), SetPackage("exterior")])
    call.turn("Okay.", [])
    call.turn("Add the clay bar.", [AddAddOn("clay_wax")])
    request = call.ask("Hmm.")
    one = (
        "(You told them what the add-on clay bar and wax (id clay_wax) would add and what "
        "their total would be with it, and asked whether to include it. It is not in their "
        "quote.)"
    )
    assert one in _texts(call.messages()[-1])
    call._heard(call.session.on_model_result(request.turn, request.attempt, [], None))
    call.turn("And the headlights or the engine bay?", [
        SayPrice("headlight_restoration"), SayPrice("engine_bay")
    ])  # fmt: skip
    call.ask("Hmm.")
    several = (
        "(You told them what each of the add-ons headlight restoration (id "
        "headlight_restoration), engine bay cleaning (id engine_bay) would add, and asked "
        "whether they would like to add any of them. None of them is in their quote.)"
    )
    assert several in _texts(call.messages()[-1])
    for note in (one, several):
        assert not is_money_shaped(note) and not any(ch.isdigit() for ch in note)


def test_the_note_of_an_acknowledged_change_names_each_item_the_quote_holds(call):
    # 28 (c): the model as the one who spoke, and each item by label and menu id.
    call.turn("An SUV, with pet hair removal.", [SetVehicleClass("suv"), AddAddOn("pet_hair")])
    call.ask("The full detail.")
    assert (
        "(You told them what their quote holds: the vehicle class SUV (id suv), the add-on "
        "pet hair removal (id pet_hair).)"
    ) in _texts(call.messages()[-1])


def test_the_note_of_an_acknowledged_change_names_a_package(menu):
    events = [ChangeAcknowledged(SelectionView(None, "full", ())), CallerSpeech(2, "An SUV.")]
    [message] = render(events, menu_view(menu))
    assert _texts(message)[0] == (
        "(You told them what their quote holds: the package full detail (id full).)"
    )


def test_the_note_of_an_acknowledged_change_to_an_empty_quote_says_it_holds_nothing(menu):
    events = [ChangeAcknowledged(SelectionView(None, None, ())), CallerSpeech(3, "An SUV.")]
    [message] = render(events, menu_view(menu))
    assert _texts(message)[0] == (
        "(You told them you had taken the change, and that their quote holds nothing yet.)"
    )


def test_reply_text_beside_a_change_is_not_in_the_models_input(call):
    # 6.3, revision 29: it was not spoken, so the model is not shown it as said.
    reply = "Got it, an SUV. Which package would you like?"
    call.turn("An SUV.", [SetVehicleClass("suv")], reply)
    call.ask("The full detail.")
    messages = call.messages()
    assert_well_formed(messages)
    assert messages[1] == {
        "role": "assistant",
        "content": [
            {"type": "tool_use", "id": "turn1_call0", "name": "set_vehicle_class",
             "input": {"id": "suv"}},
        ],
    }  # fmt: skip
    assert reply not in json.dumps(messages)


def test_the_note_for_a_question_naming_one_add_on_names_it(menu):
    events = [AddOnsOffered(("odor_treatment",)), CallerSpeech(3, "No thanks.")]
    [message] = render(events, menu_view(menu))
    assert _texts(message)[0] == (
        "(You told them about the add-on odor treatment (id odor_treatment), and asked "
        "whether they would like to hear about it or keep their quote as it is.)"
    )


def test_the_price_lines_note_with_no_add_on_held_names_the_package_and_the_vehicle(menu):
    events = [PriceLineSpoken(SelectionView("van", "exterior", ())), CallerSpeech(3, "Okay.")]
    [message] = render(events, menu_view(menu))
    assert _texts(message)[0] == (
        "(You told them what their quote costs so far: the package exterior detail (id "
        "exterior) for the vehicle class van (id van), and asked how that sounds.)"
    )


def test_every_fixed_line_marker_has_a_note():
    markers = {kind.value for kind in SpeechKind if kind not in OWN_EVENT_KINDS}
    assert set(FIXED_LINE_NOTES) == markers
    for note in FIXED_LINE_NOTES.values():
        assert not is_money_shaped(note) and not any(ch.isdigit() for ch in note)


def test_a_view_that_ends_with_the_models_own_turn_is_refused(menu):
    view = [FixedLineSpoken("opening"), CallerSpeech(1, "Hi."), ModelReply(1, "Hello.")]
    with pytest.raises(ValueError):
        render(view, menu_view(menu))


def test_outcomes_render_in_proposal_order_whatever_their_order_in_the_view(menu):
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
    messages = render(view, menu_view(menu))
    assert_well_formed(messages)
    assert [b["id"] for b in _blocks(messages, "tool_use")] == ["turn1_call0", "turn1_call1"]


# --- 6.4, revision 27: the two forms of the off-menu line (evidence 25 (a)) ----------

# Hand-copied. Since part B of revision 32 neither form, and neither note,
# says that a person can help (6.4, 6.6, item 31 (h)).
FIRST_FORM = "I can't give a price for that here, and your current quote hasn't changed."
FIRST_NOTE = (
    "(You told them you cannot give a price for that here, and that their current "
    "quote has not changed.)"
)
SECOND_FORM = "I can't give a price for that here."
SECOND_NOTE = "(You told them you cannot give a price for that here.)"
PACKAGE_QUESTION = "Are you looking to have the inside cleaned, the outside, or both?"


def _vehicle_only(call):
    call.turn("An SUV.", [SetVehicleClass("suv")])


def _read_back_with_pet_hair(call):
    call.turn(
        "An SUV, full detail, pet hair.",
        [SetVehicleClass("suv"), SetPackage("full"), AddAddOn("pet_hair")],
    )
    call.turn("Okay.", [])  # the price line's answer (6.2 rule 2)
    call.turn("No, that's all.", [])  # the add-on question's answer
    assert call.session.state is State.READ_BACK


def _off_menu(call, proposals):
    """The lines one response speaks, and the off-menu notes of the next input."""
    before = len(call.sent)
    call.turn("Do you do boats?", proposals)
    spoken = call.sent[before:]
    call.ask("Okay.")
    texts = [t for m in call.messages() if m["role"] == "user" for t in _texts(m)]
    return spoken, [t for t in texts if t in (FIRST_NOTE, SECOND_NOTE)]


def test_the_two_forms_are_worded_apart_and_neither_names_a_person():
    assert FIXED_LINES.off_menu == FIRST_FORM
    assert FIXED_LINES.off_menu_changed == SECOND_FORM
    assert f"({FIXED_LINE_NOTES['off_menu']})" == FIRST_NOTE
    assert f"({FIXED_LINE_NOTES['off_menu_changed']})" == SECOND_NOTE
    for text in (FIRST_FORM, FIRST_NOTE, SECOND_FORM, SECOND_NOTE):
        assert "person" not in text
    assert FIRST_FORM != SECOND_FORM and FIRST_NOTE != SECOND_NOTE


def test_a_decline_alone_speaks_the_first_form(call):
    _vehicle_only(call)
    spoken, notes = _off_menu(call, [DeclineOffMenu()])
    assert [s.text for s in spoken] == [FIRST_FORM, PACKAGE_QUESTION]
    assert notes == [FIRST_NOTE]


@pytest.mark.parametrize(
    "proposals",
    [
        [DeclineOffMenu(), RemoveAddOn("pet_hair")],
        [RemoveAddOn("pet_hair"), DeclineOffMenu()],
    ],
    ids=["decline_then_change", "change_then_decline"],
)
def test_a_decline_beside_a_change_speaks_the_second_form_in_either_order(call, proposals):
    _read_back_with_pet_hair(call)
    version = call.session.version
    spoken, notes = _off_menu(call, proposals)
    assert [s.kind for s in spoken] == [SpeechKind.OFF_MENU_CHANGED, SpeechKind.READ_BACK]
    assert spoken[0].text == SECOND_FORM
    assert call.session.version == version + 1
    # Nothing sent in the response, and no note of it, says the quote is unchanged.
    assert not any("changed" in s.text for s in spoken)
    assert notes == [SECOND_NOTE]


def test_a_change_that_leaves_the_quote_incomplete_counts(call):
    spoken, notes = _off_menu(call, [DeclineOffMenu(), SetVehicleClass("suv")])
    assert [s.text for s in spoken] == ["Got it, your SUV.", SECOND_FORM, PACKAGE_QUESTION]
    assert notes == [SECOND_NOTE]


@pytest.mark.parametrize(
    "beside",
    [RemoveAddOn("boat_wax"), RemoveAddOn("clay_wax")],
    ids=["rejected", "accepted_no_op"],
)
def test_a_rejected_proposal_or_a_no_op_beside_the_decline_speaks_the_first_form(call, beside):
    _read_back_with_pet_hair(call)
    version = call.session.version
    spoken, notes = _off_menu(call, [DeclineOffMenu(), beside])
    accepted = [e.accepted for e in call.session.view if isinstance(e, ProposalOutcome)][-1]
    assert accepted is (beside.id == "clay_wax")
    assert call.session.version == version
    assert spoken[0].text == FIRST_FORM
    assert SECOND_FORM not in [s.text for s in spoken]
    assert notes == [FIRST_NOTE]


def test_a_price_answer_beside_the_decline_speaks_the_first_form(call):
    _vehicle_only(call)
    spoken, notes = _off_menu(call, [DeclineOffMenu(), SayPrice("pet_hair")])
    assert [s.kind for s in spoken] == [
        SpeechKind.OFF_MENU,
        SpeechKind.PRICE,
        SpeechKind.ASK_PACKAGE,
    ]
    assert spoken[0].text == FIRST_FORM
    assert notes == [FIRST_NOTE]


def test_two_declines_beside_a_change_speak_the_second_form_twice(call):
    # The response decides the form, not each decline.
    _read_back_with_pet_hair(call)
    spoken, notes = _off_menu(call, [DeclineOffMenu(), RemoveAddOn("pet_hair"), DeclineOffMenu()])
    assert [s.text for s in spoken[:2]] == [SECOND_FORM, SECOND_FORM]
    assert [s.kind for s in spoken[2:]] == [SpeechKind.READ_BACK]
    assert notes == [SECOND_NOTE, SECOND_NOTE]
