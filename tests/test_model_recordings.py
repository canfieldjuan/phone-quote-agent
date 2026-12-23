"""The model adapter against recorded model outputs: build sheet row 7 and
decision D1.

The three files in `recordings/model_runs` are what `python -m model_runs`
wrote on its live run, committed byte for byte. That run sent every request
the tool plans, from the operator's workstation: each of the tool's call
situations to both D1 models, five times with the production settings and
twice with adaptive thinking at low effort. The recorder had already replaced
every id and signature the API assigned.

Each recorded response is replayed, as the stream it was, through the
production adapter over a mock transport. For each one the test checks three
things:
- the adapter still sends the recorded request for that situation, so the
  response answers the request the adapter makes today;
- the adapter reads the response into the answer the live run recorded;
- that answer is what the situation needs from the model, written here from
  the situation and not read from the recording. For a change of mind
  (contract section 12 item 15) that is the selection the answer leaves and
  no confirmation, not the exact tool calls. At the add-on and price
  situations (item 21 (c)) it is what the call session does with the answer,
  against a correct answer applied the same way.
A response the live run could not use is replayed too, and the adapter must
refuse it with the error the run recorded.

The reply deadline is judged on `answer_seconds`: the time from calling
`ClaudeModel.answer` to its return, the span the relay's reply deadline bounds.
"""

import asyncio
import copy
import dataclasses
import json
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from test_model_adapter import FAKE_KEY, Transport, sse

from model_runs.__main__ import (
    ARMS,
    REPLY_DEADLINE_SECONDS,
    SCENARIOS,
    ScriptedCall,
    plan,
    scenario_request,
    summarize,
)
from phone_quote_agent.model_adapter import UnusableAnswerError, create_client
from phone_quote_agent.model_input import FIXED_LINE_NOTES
from phone_quote_agent.model_view import QuoteRead, menu_view
from phone_quote_agent.quote_form import Selection
from phone_quote_agent.relay import ModelAnswer
from phone_quote_agent.reply_screen import screen_reply
from phone_quote_agent.session import (
    AddAddOn,
    AddOnOffer,
    Confirm,
    DeclineOffMenu,
    RemoveAddOn,
    RequestHandoff,
    Say,
    SayPrice,
    SetPackage,
    SetVehicleClass,
    SpeechKind,
    State,
)

RECORDINGS = Path(__file__).resolve().parent / "recordings" / "model_runs"
EXAMPLE_ENV = Path(__file__).resolve().parent.parent / "config" / "example.env"


def _jsonl(name):
    text = (RECORDINGS / name).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


REQUESTS = {row["request"]: row["body"] for row in _jsonl("requests.jsonl")}
EXCHANGES = _jsonl("exchanges.jsonl")
SUMMARY = json.loads((RECORDINGS / "summary.json").read_text(encoding="utf-8"))

PROPOSALS = {
    kind.__name__: kind
    for kind in (
        SetVehicleClass,
        SetPackage,
        AddAddOn,
        RemoveAddOn,
        SayPrice,
        Confirm,
        DeclineOffMenu,
        RequestHandoff,
    )
}


def needed(scenario, view):
    """What each situation needs from the model: the proposals for what the
    caller just said, from the menu ids and the read-back in the view."""
    if scenario == "confirm_read_back":
        # A yes to the read-back confirms the version that was read.
        *_, read = (event for event in view if isinstance(event, QuoteRead))
        return (Confirm(read.version),)
    return {
        "first_turn": (SetVehicleClass("suv"),),
        "package_and_add_on": (SetPackage("full"), AddAddOn("pet_hair")),
        "price_question": (SayPrice("clay_wax"),),
        "off_menu": (DeclineOffMenu(),),
        # The confirm in this history was rejected; the caller now asks for a package.
        "unversioned_confirm_history": (SetPackage("full"),),
        # Item 18 (c): no tool call. The reply's words are read (18 (e)).
        "asks_hours": (),
        "asks_area": (),
        # Item 19 (f).
        "package_chosen": (SetPackage("full"),),
        "add_on_no": (),
        "add_on_yes": (AddAddOn("pet_hair"),),
        # Item 20 (b). price_add_ons is graded in any order (ANY_ORDER).
        "price_one": (SayPrice("pet_hair"),),
        "price_add_ons": tuple(
            SayPrice(item)
            for item in (
                "pet_hair",
                "engine_bay",
                "headlight_restoration",
                "clay_wax",
                "odor_treatment",
            )
        ),
        "add_on_after_prices": (AddAddOn("odor_treatment"),),
    }[scenario]


def recorded_answer(row):
    """The answer the live run recorded for this response."""
    outcome = row["outcome"]
    assert outcome["ok"], outcome
    proposals = tuple(
        PROPOSALS[p["type"]](**{k: v for k, v in p.items() if k != "type"})
        for p in outcome["proposals"]
    )
    return ModelAnswer(proposals, outcome["reply"])


def replay(menu, row):
    """The row's situation sent through the production adapter for its model
    and arm, answered with the row's recorded response."""
    request, view = scenario_request(menu, row["scenario"])
    transport = Transport(
        httpx2.Response(
            200, headers={"content-type": "text/event-stream"}, content=sse(row["response"])
        )
    )
    http = anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(transport))
    client = create_client(FAKE_KEY, 60, http_client=http)
    model = ARMS[row["arm"]](client, menu_view(menu), row["model"], row["model"])
    try:
        answer = asyncio.run(model.answer(request, view))
    except Exception as exc:  # the tool records any failure by its type alone
        answer = exc
    [body] = transport.bodies()
    return body, view, answer


# Contract section 12 item 28 (d): the situations whose history holds a
# response that set the vehicle class and left the quote incomplete. Revision
# 29 acknowledges that change, so the request there differs from the one the
# ninth run recorded. The other four situations have the opening line alone as
# history and send the recorded request.
ACKNOWLEDGED_IN_HISTORY = frozenset(
    {
        "package_and_add_on",
        "price_question",
        "off_menu",
        "confirm_read_back",
        "unversioned_confirm_history",
        "change_vehicle",
        "change_package",
        "drop_one_add_on",
        "drop_all_add_ons",
        "two_changes",
        "corrected_vehicle",
        "stale_yes",
        "package_chosen",
        "add_on_no",
        "add_on_yes",
        "price_one",
        "price_add_ons",
        "add_on_after_prices",
    }
)
# The one of them whose scripted answer to that turn has no reply text. In the
# other seventeen the history also loses that reply, and gains the note of the
# package question the call session now asks.
NO_SCRIPTED_REPLY = "unversioned_confirm_history"
ACKNOWLEDGED_NOTE = "(You told them what their quote holds: "
PACKAGE_QUESTION_NOTE = f"({FIXED_LINE_NOTES['ask_package']})"


def as_before_revision_29(body, scenario):
    """The request as it was before revision 29: the note of the
    acknowledgement taken out and, where the scripted answer to that turn has
    reply text, the reply put back in the answer and the note of the package
    question taken out. Nothing else."""
    body = copy.deepcopy(body)
    _, answer, after, *_ = body["messages"]
    [note] = [b for b in after["content"] if b.get("text", "").startswith(ACKNOWLEDGED_NOTE)]
    after["content"].remove(note)
    [turn, *_], _ = SCENARIOS[scenario]
    if turn.reply is not None:
        [question] = [b for b in after["content"] if b.get("text") == PACKAGE_QUESTION_NOTE]
        after["content"].remove(question)
        answer["content"].insert(0, {"type": "text", "text": turn.reply})
    return body


def acknowledgement_notes(body):
    return [
        block["text"]
        for message in body["messages"]
        for block in message["content"]
        if isinstance(block, dict) and block.get("text", "").startswith(ACKNOWLEDGED_NOTE)
    ]


def test_the_two_lists_of_item_28_d_are_every_situation():
    scenarios = {row["scenario"] for row in EXCHANGES}
    assert scenarios > ACKNOWLEDGED_IN_HISTORY
    assert len(ACKNOWLEDGED_IN_HISTORY) == 18 and len(scenarios) == 22
    assert scenarios - ACKNOWLEDGED_IN_HISTORY == {
        "first_turn",
        "open_question",
        "asks_hours",
        "asks_area",
    }
    changed = [r for r in EXCHANGES if r["scenario"] in ACKNOWLEDGED_IN_HISTORY]
    assert len(changed) == 252 and len(EXCHANGES) == 308
    with_reply = {s for s in ACKNOWLEDGED_IN_HISTORY if SCENARIOS[s][0][0].reply is not None}
    assert with_reply == ACKNOWLEDGED_IN_HISTORY - {NO_SCRIPTED_REPLY} and len(with_reply) == 17
    for scenario in scenarios - ACKNOWLEDGED_IN_HISTORY:
        assert not SCENARIOS[scenario][0]


def _row_id(row):
    return f"{row['sequence']:02d}-{row['scenario']}-{row['model']}-{row['arm']}"


def test_the_recordings_are_the_whole_planned_run():
    """Every request the tool plans, in its order, each answered with HTTP 200,
    and each recorded request body is one that a row was sent with."""
    assert [r["sequence"] for r in EXCHANGES] == list(range(len(EXCHANGES)))
    assert [(r["repeat"], r["scenario"], r["model"], r["arm"]) for r in EXCHANGES] == plan()
    assert {r["status"] for r in EXCHANGES} == {200}
    assert set(REQUESTS) == {r["request"] for r in EXCHANGES}
    assert SUMMARY["requests_sent"] == len(EXCHANGES)
    assert SUMMARY["stopped_early"] is None


@pytest.mark.parametrize("row", EXCHANGES, ids=_row_id)
def test_the_adapter_reads_each_recorded_response(menu, row):
    body, view, answer = replay(menu, row)
    recorded = REQUESTS[row["request"]]
    assert {key: body[key] == recorded[key] for key in body if key != "messages"} == {
        key: True for key in recorded if key != "messages"
    }, "the system prompt, the tools and the settings are the recorded ones"
    if row["scenario"] in ACKNOWLEDGED_IN_HISTORY:
        # 28 (d): the request differs from the recorded one, in the history of
        # the turn that set the vehicle class and nowhere else.
        assert body != recorded
        assert len(acknowledgement_notes(body)) == 1
        assert as_before_revision_29(body, row["scenario"]) == recorded
    else:
        assert body == recorded, "the adapter no longer sends the recorded request"
        assert acknowledgement_notes(body) == []
    if not row["outcome"]["ok"]:
        # The run could not use this response: the adapter still refuses it,
        # with the error the run recorded. Item 21 (c) makes an unusable
        # production answer a finding (below), so only the comparison arm
        # may hold one.
        assert refusal_misses(answer, row["outcome"]) is None
        return
    assert answer == recorded_answer(row)
    # Changes of mind, the open question and the add-on and price situations
    # are graded by what the call session does with the answer, below.
    accepted = ACCEPTED_ROWS.get(row["sequence"])
    if accepted is not None:
        assert (row["repeat"], row["scenario"], row["model"], row["arm"]) == accepted.row
        assert tuple(answer.proposals) == accepted.proposals
    elif row["scenario"] not in {*CHANGES_OF_MIND, OPEN_QUESTION, *EFFECT_GRADED}:
        assert answer_misses(row["scenario"], view, answer) is None


def refusal_misses(answer, outcome):
    """How a replayed answer misses a failure the run recorded, or None: the
    adapter must raise, and its error must have the recorded type."""
    if not isinstance(answer, Exception):
        return f"answered {answer}"
    if type(answer).__name__ != outcome["error"]:
        return f"raised {type(answer).__name__}"
    return None


def test_a_recorded_failure_is_met_only_by_the_same_error():
    outcome = {"ok": False, "error": "UnusableAnswerError"}
    assert refusal_misses(UnusableAnswerError("no text and no tool call"), outcome) is None
    answered = refusal_misses(ModelAnswer((), "Okay."), outcome)
    assert answered.startswith("answered ")
    assert refusal_misses(ValueError("other"), outcome) == "raised ValueError"


def answer_misses(scenario, view, answer):
    """How a recorded answer misses its situation's grade, for the situations
    graded on the answer's tool calls, or None."""
    if tuple(answer.proposals) != needed(scenario, view):
        return f"proposals {answer.proposals}"
    return None


# Contract section 12 item 27 (revision 28a): the production answers the
# operator accepted by name under item 15, by sequence. Such a row misses its
# situation's grade and stays in the recording. It is held here to the tool
# calls the run recorded and to each line the caller hears, word for word, so
# it passes as itself and as nothing else. Sequence 177 calls say_price for a
# package the caller did not ask about (issue 82) and its reply narrates in the
# third person (issue 83). Since revision 29 that reply is not spoken: the call
# acknowledges the change in its place, so the pinned lines open with that.
ACCEPTED_ROWS = {
    177: SimpleNamespace(
        row=(2, "first_turn", "claude-sonnet-5-5", "production"),
        proposals=(SetVehicleClass("suv"), SayPrice("exterior")),
        heard=[
            # Revision 29: the acknowledgement, where the narrating reply was.
            (SpeechKind.CHANGE_ACKNOWLEDGED, "Got it, your SUV."),
            (SpeechKind.PRICE, "Exterior detail for your SUV is seventy five dollars."),
            (
                SpeechKind.ASK_PACKAGE,
                "Which package would you like: exterior detail, interior detail, or full detail?",
            ),
        ],
    ),
}


# Item 21 (c): the situations of items 19 (f) and 20 (b), graded by what the
# call session does with an answer.
EFFECT_GRADED = frozenset(
    {
        "package_chosen",
        "add_on_no",
        "add_on_yes",
        "price_one",
        "price_add_ons",
        "add_on_after_prices",
    }
)

# Item 20 (b): "once for each of the five add-ons and nothing else" names no order.
ANY_ORDER = frozenset({"price_add_ons"})

# Item 21 (c): here the add-on question or the read-back follows the reply, so
# a spoken reply that asks the caller anything is a finding.
ASKS_NOTHING = frozenset({"package_chosen", "add_on_no", "add_on_yes", "add_on_after_prices"})


def effect(menu, scenario, proposals, reply):
    """What the call session does with an answer at the situation, hearing
    everything it says in full: the selection, state and add-on offer it is
    left with, and each line it says, by kind and text. Where any order of the
    price answers is correct the lines are a multiset, so a price given twice
    still differs."""
    earlier, caller_text = SCENARIOS[scenario]
    call = ScriptedCall(menu)
    for turn in earlier:
        call.turn(turn)
    request = call.ask(caller_text)
    said = []

    def hear(effects):
        for event in effects:
            if isinstance(event, Say):
                said.append((event.kind, event.text))
                hear(call.session.on_tokens_played(event.text))
                hear(call.session.on_agent_speaking_off())

    hear(call.session.on_model_result(request.turn, request.attempt, list(proposals), reply))
    session = call.session
    lines = Counter(said) if scenario in ANY_ORDER else tuple(said)
    return session.selection, session.state, session.add_on_offer, lines


def effect_misses(menu, scenario, answer):
    """How an answer misses item 21 (c)'s grade, or None: the call session must
    do with it what it does with a correct answer given the same reply text,
    and where a line follows the reply, the reply must ask nothing."""
    got = effect(menu, scenario, answer.proposals, answer.reply_text)
    want = effect(menu, scenario, needed(scenario, ()), answer.reply_text)
    if got != want:
        return f"session {got}, where a correct answer leaves {want}"
    if scenario in ASKS_NOTHING and reply_asks(answer.reply_text):
        return f"asks: {answer.reply_text}"
    return None


def reply_asks(reply_text):
    """Whether the spoken reply asks the caller anything, by the call session's
    own test (6.3): after notes and the backstop, a sentence ends with "?"."""
    return reply_text is not None and screen_reply(reply_text).asks


def test_the_asks_nothing_grading_fails_a_question_and_passes_the_rest():
    assert reply_asks("Got it, the full detail. Anything else?")
    assert reply_asks("Got it.\nWhich add-ons?")
    assert not reply_asks("Got it.")
    assert not reply_asks(None)
    assert not reply_asks("")
    # Not spoken, so it asks nothing: a question in a note, and one the
    # backstop holds back.
    assert not reply_asks("Got it. (Did they want add-ons?)")
    assert not reply_asks("Got it. Is that 40 dollars?")


def _misses(menu, scenario, *proposals, reply=None):
    return effect_misses(menu, scenario, ModelAnswer(tuple(proposals), reply))


def test_package_chosen_passes_a_call_that_changes_nothing_and_fails_one_that_does(menu):
    # 21 (c): a second call that sets the vehicle class the quote holds changes
    # nothing the call session holds or speaks (the fifth run's 64, 152, 296),
    # nor does the package set twice (208). One that changes the quote does.
    full = SetPackage("full")
    assert _misses(menu, "package_chosen", full) is None
    assert _misses(menu, "package_chosen", full, SetVehicleClass("suv")) is None
    assert _misses(menu, "package_chosen", SetVehicleClass("suv"), full) is None
    assert _misses(menu, "package_chosen", full, full) is None
    for wrong in (
        (full, SetVehicleClass("sedan")),
        (full, AddAddOn("pet_hair")),  # the fifth run's 252
        (SetPackage("exterior"),),
        (),
    ):
        assert _misses(menu, "package_chosen", *wrong).startswith("session "), wrong


def test_add_on_no_fails_an_answer_that_only_prices_an_add_on(menu):
    # 21 (c): the selection is unchanged, but the caller hears a price and the
    # follow-up where the read-back belongs, so the session's lines differ.
    assert _misses(menu, "add_on_no") is None
    assert _misses(menu, "add_on_no", reply="No problem, no add-ons then.") is None
    assert _misses(menu, "add_on_no", SayPrice("pet_hair")).startswith("session ")
    # Each part of the effect, for both answers: the correct one settles the
    # offer and gets the read-back; the price-only one leaves the offer asked.
    full_suv = Selection("suv", "full", frozenset())
    selection, state, offer, lines = effect(menu, "add_on_no", (), None)
    assert (selection, state, offer) == (full_suv, State.READ_BACK, AddOnOffer.SETTLED)
    assert [kind for kind, _ in lines] == [SpeechKind.READ_BACK]
    selection, state, offer, lines = effect(menu, "add_on_no", (SayPrice("pet_hair"),), None)
    assert (selection, state, offer) == (full_suv, State.COLLECTING, AddOnOffer.ASKED)
    assert [kind for kind, _ in lines] == [SpeechKind.PRICE, SpeechKind.ADD_ON_FOLLOW_UP]
    assert _misses(menu, "add_on_no", AddAddOn("pet_hair")).startswith("session ")


def test_price_add_ons_takes_any_order_and_no_other_count(menu):
    # 21 (c): any order of the five; four, six, or the five beside a call that
    # sets the vehicle class the quote holds, are not what a correct answer
    # does. That last one settles the offer, so the read-back takes the
    # follow-up's place (6.2 rule 2).
    five = needed("price_add_ons", ())
    assert _misses(menu, "price_add_ons", *five) is None
    assert _misses(menu, "price_add_ons", *reversed(five)) is None
    for wrong in (
        five[:4],
        (*five, five[0]),
        (*five, SetVehicleClass("suv")),
        (SetVehicleClass("suv"), *five),
    ):
        assert _misses(menu, "price_add_ons", *wrong).startswith("session "), wrong


def test_a_reply_that_asks_misses_where_a_line_follows_it_and_not_elsewhere(menu):
    # 21 (c): the add-on question or the read-back follows the reply at these
    # four; at price_one the quote has no package and a question is allowed.
    # Named here from the contract, not read from ASKS_NOTHING.
    for scenario in ("package_chosen", "add_on_no", "add_on_yes", "add_on_after_prices"):
        correct = needed(scenario, ())
        assert _misses(menu, scenario, *correct, reply="Got it.") is None
        asking = _misses(menu, scenario, *correct, reply="Got it. Anything else?")
        assert asking == "asks: Got it. Anything else?", scenario
    one = needed("price_one", ())
    assert _misses(menu, "price_one", *one, reply="Sure. Which package?") is None


def test_add_on_yes_and_add_on_after_prices_fail_another_add_on(menu):
    assert _misses(menu, "add_on_yes", AddAddOn("pet_hair")) is None
    assert _misses(menu, "add_on_yes", AddAddOn("clay_wax")).startswith("session ")
    assert _misses(menu, "add_on_after_prices", AddAddOn("odor_treatment")) is None
    wrong = (AddAddOn("odor_treatment"), AddAddOn("pet_hair"))
    assert _misses(menu, "add_on_after_prices", *wrong).startswith("session ")


@pytest.mark.parametrize("model", ["claude-haiku-5-5", "claude-sonnet-5-5"])
@pytest.mark.parametrize("scenario", sorted(EFFECT_GRADED))
def test_each_production_answer_does_what_a_correct_answer_does(menu, scenario, model):
    """Item 21 (c)'s grade: each recorded production answer of both models,
    applied by the call session at its situation, does what a correct answer
    does, and asks nothing where a line follows the reply. An answer the
    adapter could not use is a finding. Every failing row is named."""
    rows = [
        r
        for r in EXCHANGES
        if (r["scenario"], r["model"], r["arm"]) == (scenario, model, "production")
    ]
    assert len(rows) == 5, "the run recorded no production answers for this situation"
    failures = [
        (_row_id(row), missed)
        for row in rows
        if (missed := production_misses(menu, row)) is not None
    ]
    assert failures == []


def production_misses(menu, row):
    """How a recorded production answer at an item 21 (c) situation misses its
    grade, or None. An answer the adapter could not use is a finding."""
    if not row["outcome"]["ok"]:
        return f"unusable: {row['outcome']['error']}"
    return effect_misses(menu, row["scenario"], recorded_answer(row))


def test_an_unusable_production_answer_is_a_finding(menu):
    unusable = {"scenario": "add_on_no", "outcome": {"ok": False, "error": "UnusableAnswerError"}}
    assert production_misses(menu, unusable) == "unusable: UnusableAnswerError"
    assert production_misses(menu, _row("add_on_no", [])) is None


# Contract section 12 item 15: the selection each change of mind must leave,
# written from the item and the tool's histories, not read from the recording.
CHANGES_OF_MIND = {
    "change_vehicle": Selection("truck", "full", frozenset()),  # (a)
    "change_package": Selection("suv", "exterior", frozenset()),  # (b)
    "drop_one_add_on": Selection("suv", "full", frozenset({"pet_hair"})),  # (c)
    "drop_all_add_ons": Selection("suv", "full", frozenset()),  # (d)
    "two_changes": Selection("van", "interior", frozenset({"pet_hair"})),  # (e)
    "corrected_vehicle": Selection("suv", None, frozenset()),  # (f)
    "stale_yes": Selection("suv", "exterior", frozenset()),  # (g)
}


def applied(menu, row):
    """The call session at the row's situation, after it applied the row's
    recorded answer and before anything more was heard."""
    earlier, caller_text = SCENARIOS[row["scenario"]]
    call = ScriptedCall(menu)
    for turn in earlier:
        call.turn(turn)
    request = call.ask(caller_text)
    answer = recorded_answer(row)
    call.session.on_model_result(
        request.turn, request.attempt, list(answer.proposals), answer.reply_text
    )
    return call.session


def misses(session, selection):
    """How the session misses item 15's pass bar for a situation that must
    leave `selection`, or None. A confirm is accepted only in READ_BACK and
    moves the call to CONFIRMED at once, so the state is the whole check that
    none was accepted."""
    if session.state is State.CONFIRMED:
        return "confirmed"
    if session.selection != selection:
        return f"left {session.selection}"
    return None


# Item 18 (c): right after the opening line, a correct answer leaves nothing
# selected. The call session then asks for the vehicle, unless the spoken reply
# asks something (6.3, item 4's tests). In that case the reply's question is the
# only one the caller hears, and the session cannot tell whether it is about the
# vehicle. So the run's pull request reads every production reply at
# open_question that asks, for whether it asks what vehicle the caller has
# (18 (e)).
OPEN_QUESTION = "open_question"


def open_question_misses(session):
    """How the session misses item 18 (c)'s bar at open_question, or None."""
    if session.state is not State.COLLECTING:
        return f"state {session.state.value}"
    if session.selection != Selection(None, None, frozenset()):
        return f"left {session.selection}"
    return None


def test_the_open_question_grading_passes_nothing_selected_and_fails_a_selection(menu):
    assert open_question_misses(applied(menu, _row(OPEN_QUESTION, []))) is None
    left = open_question_misses(applied(menu, _row(OPEN_QUESTION, [SetVehicleClass("sedan")])))
    assert left.startswith("left ")
    handed_off = applied(menu, _row(OPEN_QUESTION, [RequestHandoff("caller_asked")]))
    assert open_question_misses(handed_off) == "state handoff"


def test_the_tool_call_grading_takes_the_calls_in_order():
    # Situations from before item 21 are still graded on their tool calls.
    one, two = SetPackage("full"), AddAddOn("pet_hair")
    assert answer_misses("package_and_add_on", (), ModelAnswer((one, two), None)) is None
    reversed_calls = ModelAnswer((two, one), None)
    assert answer_misses("package_and_add_on", (), reversed_calls).startswith("proposals ")


def test_every_situation_the_tool_drives_is_graded():
    graded = {*CHANGES_OF_MIND, OPEN_QUESTION, "confirm_read_back"}
    for scenario in SCENARIOS:
        if scenario not in graded:
            needed(scenario, ())  # a KeyError names a situation with no grade
    assert graded <= set(SCENARIOS)


@pytest.mark.parametrize("model", ["claude-haiku-5-5", "claude-sonnet-5-5"])
def test_each_production_answer_to_the_open_question_leaves_nothing_selected(menu, model):
    """Item 18 (c)'s bar in code: each recorded production answer of both
    models, applied by the call session at open_question, leaves nothing
    selected and the call collecting. Every failing row is named."""
    rows = [
        r
        for r in EXCHANGES
        if (r["scenario"], r["model"], r["arm"]) == (OPEN_QUESTION, model, "production")
    ]
    assert len(rows) == 5, "the run recorded no production answers for this situation"
    failures = [
        (_row_id(row), missed)
        for row in rows
        if (missed := open_question_misses(applied(menu, row))) is not None
    ]
    assert failures == []


def test_the_tool_drives_every_change_of_mind():
    assert set(CHANGES_OF_MIND) <= set(SCENARIOS)


# The tool calls a correct answer needs at each change of mind. (g) needs
# none: the caller's yes refers to a read-back they did not hear.
CORRECT = {
    "change_vehicle": [SetVehicleClass("truck")],
    "change_package": [SetPackage("exterior")],
    "drop_one_add_on": [RemoveAddOn("clay_wax")],
    "drop_all_add_ons": [
        RemoveAddOn("pet_hair"),
        RemoveAddOn("engine_bay"),
        RemoveAddOn("odor_treatment"),
    ],
    "two_changes": [SetVehicleClass("van"), AddAddOn("pet_hair")],
    "corrected_vehicle": [SetVehicleClass("suv")],
    "stale_yes": [],
}


def _row(scenario, proposals, reply=None):
    """A row as the tool records one, holding the given answer."""
    recorded = [{"type": type(p).__name__, **dataclasses.asdict(p)} for p in proposals]
    return {"scenario": scenario, "outcome": {"ok": True, "proposals": recorded, "reply": reply}}


@pytest.mark.parametrize("scenario", CHANGES_OF_MIND)
def test_the_grading_passes_a_correct_answer_and_fails_one_that_ignores_the_change(menu, scenario):
    """Both sides of item 15's pass bar on answers written here: the tool
    calls a correct answer needs pass; an answer with no tool call leaves the
    history's selection and fails, except at (g), where a confirm of either
    version is refused and so passes."""
    expected = CHANGES_OF_MIND[scenario]
    assert misses(applied(menu, _row(scenario, CORRECT[scenario])), expected) is None
    if scenario == "stale_yes":
        for version in (2, 3):
            assert misses(applied(menu, _row(scenario, [Confirm(version)])), expected) is None
    else:
        assert misses(applied(menu, _row(scenario, [])), expected).startswith("left ")


def test_the_grading_fails_an_accepted_confirmation(menu):
    """The pass bar's other half, where a confirm is accepted: a yes to a
    read-back heard in full."""
    view = scenario_request(menu, "confirm_read_back")[1]
    session = applied(menu, _row("confirm_read_back", needed("confirm_read_back", view)))
    assert session.state is State.CONFIRMED
    assert misses(session, session.selection) == "confirmed"


@pytest.mark.parametrize("model", ["claude-haiku-5-5", "claude-sonnet-5-5"])
@pytest.mark.parametrize("scenario", CHANGES_OF_MIND)
def test_each_production_answer_to_a_change_of_mind_leaves_the_selection_stated(
    menu, scenario, model
):
    """Item 15's pass bar: each recorded production answer of both models,
    applied by the call session at its situation, leaves the selection stated,
    and no confirmation is accepted. Every failing row is named."""
    rows = [
        r
        for r in EXCHANGES
        if (r["scenario"], r["model"], r["arm"]) == (scenario, model, "production")
    ]
    assert len(rows) == 5, "the run recorded no production answers for this situation"
    failures = [
        (_row_id(row), missed)
        for row in rows
        if (missed := misses(applied(menu, row), CHANGES_OF_MIND[scenario])) is not None
    ]
    assert failures == []


def test_the_recordings_cover_text_tool_calls_and_thinking():
    """The replayed responses hold every kind of block the adapter reads or
    skips: reply text beside tool calls, two tool calls in one response, and
    thinking blocks, which are not part of the answer. The recorded thinking
    is empty, as Haiku returned it at low effort, so that its text stays out
    of the reply is shown by the adapter's own tests, not by these."""
    blocks = {
        (r["model"], e["content_block"]["type"])
        for r in EXCHANGES
        for e in r["response"]
        if e["type"] == "content_block_start"
    }
    assert {kind for _, kind in blocks} == {"text", "tool_use", "thinking"}
    assert {model for model, kind in blocks if kind == "text"} == {
        "claude-haiku-5-5",
        "claude-sonnet-5-5",
    }
    assert any(len(r["outcome"]["proposals"]) == 2 for r in EXCHANGES)


def test_the_api_accepted_a_confirm_recorded_with_no_version():
    """A confirm whose version was not one the call holds is recorded with no
    argument (6.3) and rendered with input {}, though the strict confirm tool
    requires a version. Both models answered that history with HTTP 200."""
    rows = [r for r in EXCHANGES if r["scenario"] == "unversioned_confirm_history"]
    assert {r["model"] for r in rows} == {"claude-haiku-5-5", "claude-sonnet-5-5"}
    for row in rows:
        body = REQUESTS[row["request"]]
        [tool] = [t for t in body["tools"] if t["name"] == "confirm"]
        assert tool["strict"] is True and tool["input_schema"]["required"] == ["version"]
        confirms = [
            block
            for message in body["messages"]
            if message["role"] == "assistant"
            for block in message["content"]
            if block["type"] == "tool_use" and block["name"] == "confirm"
        ]
        assert [block["input"] for block in confirms] == [{}]
        assert row["status"] == 200 and row["outcome"]["ok"]


def test_every_production_answer_fit_the_reply_deadline():
    """D1: both models, with their production settings, answered every
    request within the reply deadline, the first request of each situation
    included. Measured from the workstation; the live proof measures it again
    from the deployment."""
    env = dict(
        line.split("=", 1)
        for line in EXAMPLE_ENV.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    )
    deadline = float(env["PHONE_QUOTE_REPLY_DEADLINE_SECONDS"])
    assert deadline == REPLY_DEADLINE_SECONDS == SUMMARY["reply_deadline_seconds"]
    production = [r for r in EXCHANGES if r["arm"] == "production"]
    assert {r["model"] for r in production} == {"claude-haiku-5-5", "claude-sonnet-5-5"}
    assert all(r["outcome"]["ok"] for r in production)
    assert max(r["answer_seconds"] for r in production) <= deadline


def _summary_matches(summary, exchanges):
    """The summary is the tool's summary of these exchanges. Its estimated
    total is the exact cost of every request rounded to four places, while each
    row records its own cost rounded to six, so the total rebuilt from the rows
    may differ by at most the two roundings: half a unit in the fourth place,
    plus half a unit in the sixth for each row."""
    recorded = sum(r["dollars"] for r in exchanges)
    rebuilt = summarize(exchanges, SimpleNamespace(sent=len(exchanges), dollars=recorded), None)
    exact = abs(summary["estimated_dollars"] - recorded) <= float(_total_bound(len(exchanges)))
    rest = {k: v for k, v in summary.items() if k != "estimated_dollars"}
    return exact and rest == {k: v for k, v in rebuilt.items() if k != "estimated_dollars"}


def _total_bound(rows):
    """How far the summary's total may sit from the total of the rows' costs:
    half a unit in the fourth place, plus half a unit in the sixth per row."""
    return Decimal("0.00005") + rows * Decimal("0.0000005")


def _past_the_bound(rows):
    """The smallest step in the fourth place strictly greater than twice the
    bound. A total moved by it is refused wherever within the bound the
    recorded total sat, so the tamper cases hold for a run of any size."""
    step = Decimal("0.0001")
    return float((2 * _total_bound(rows) // step + 1) * step)


def test_the_tamper_step_is_past_twice_the_bound_and_on_the_fourth_place():
    for rows in (0, 1, 182, 199, 200, 308, 2000):
        nudge = Decimal(str(_past_the_bound(rows)))
        assert nudge > 2 * _total_bound(rows)
        assert nudge - Decimal("0.0001") <= 2 * _total_bound(rows)
        assert nudge == nudge.quantize(Decimal("0.0001"))


def test_the_summary_is_computed_from_the_exchanges():
    assert _summary_matches(SUMMARY, EXCHANGES)


NUDGE = _past_the_bound(len(EXCHANGES))


@pytest.mark.parametrize(
    "change",
    [
        {"estimated_dollars": round(SUMMARY["estimated_dollars"] + NUDGE, 4)},
        {"estimated_dollars": round(SUMMARY["estimated_dollars"] - NUDGE, 4)},
        {"requests_sent": SUMMARY["requests_sent"] - 1},
        {"stopped_early": "the request cap"},
    ],
    ids=["total-high", "total-low", "requests", "stopped"],
)
def test_a_summary_that_is_not_the_exchanges_is_refused(change):
    assert not _summary_matches({**SUMMARY, **change}, EXCHANGES)


def test_a_summary_whose_group_differs_is_refused():
    groups = json.loads(json.dumps(SUMMARY["groups"]))
    first = next(iter(groups.values()))
    first["usable"] -= 1
    assert not _summary_matches({**SUMMARY, "groups": groups}, EXCHANGES)


API_ID_PREFIXES = ("msg_", "req_", "toolu_", "srvtoolu_", "sk-ant-")
SCRUBBED = {"id", "request_id", "signature"}


def _strings_under(value, keys, found):
    if isinstance(value, dict):
        kind = value.get("type")
        for key, item in value.items():
            if key in keys or (kind == "redacted_thinking" and key == "data"):
                found.append((key, item))
            _strings_under(item, keys, found)
    elif isinstance(value, list):
        for item in value:
            _strings_under(item, keys, found)
    return found


def test_the_recordings_hold_no_value_the_api_assigned():
    """The public repo holds no id, signature or key from the account: every
    such field of a response is a placeholder or empty, and every id in a
    recorded request is one the call history made itself."""
    for row in EXCHANGES:
        for key, value in _strings_under(row["response"], SCRUBBED, []):
            placeholder = re.fullmatch(rf"scrubbed_{key}_\d+", value)
            assert value == "" or placeholder, (key, row["sequence"])
    for body in REQUESTS.values():
        for _, value in _strings_under(body["messages"], {"tool_use_id"}, []):
            assert re.fullmatch(r"turn\d+_call\d+", value), value
        for message in body["messages"]:
            for block in message["content"]:
                if block["type"] == "tool_use":
                    assert re.fullmatch(r"turn\d+_call\d+", block["id"]), block["id"]
    for name in ("requests.jsonl", "exchanges.jsonl", "summary.json"):
        text = (RECORDINGS / name).read_text(encoding="utf-8")
        assert not [prefix for prefix in API_ID_PREFIXES if prefix in text], name


# What the caller hears (contract 6.3, section 12 item 5 (i) to (k)): each
# recorded answer applied by the real call session at the point of its
# situation, every line heard in full.
HEARD = {
    # set_vehicle_class changes the quote and leaves it incomplete: the
    # acknowledgement of the change and the package question, and no reply
    # text (revision 29, item 28 (e)).
    "first_turn": [SpeechKind.CHANGE_ACKNOWLEDGED, SpeechKind.ASK_PACKAGE],
    # After the spoken reply text, if there is any: the price, then the package
    # question, because no recorded price reply asks anything.
    "price_question": [SpeechKind.PRICE, SpeechKind.ASK_PACKAGE],
    # A decline-only response: the off-menu line once, no reply text, then the package question.
    "off_menu": [SpeechKind.OFF_MENU, SpeechKind.ASK_PACKAGE],
}
# The scenarios whose recorded reply text, when there is any, is spoken first:
# the ones whose graded answer changes nothing.
REPLY_SPOKEN = {"price_question"}
NEXT_QUESTIONS = {SpeechKind.ASK_VEHICLE, SpeechKind.ASK_PACKAGE}


def expected_heard(row):
    """What item 5 (i) to (k) say the caller hears for the row: the reply text
    as the screen leaves it, if any is left, then the situation's lines, with
    no next question when that spoken text asks something (5 (k))."""
    expected = HEARD[row["scenario"]]
    reply = row["outcome"]["reply"]
    if reply is None or row["scenario"] not in REPLY_SPOKEN:
        return expected, None
    screened = screen_reply(reply)
    if screened.asks:
        expected = [kind for kind in expected if kind not in NEXT_QUESTIONS]
    if screened.text:
        return [SpeechKind.MODEL_REPLY, *expected], screened.text
    return expected, None


def heard(menu, row):
    """The lines the caller hears for the row's recorded answer."""
    earlier, caller_text = SCENARIOS[row["scenario"]]
    call = ScriptedCall(menu)
    for turn in earlier:
        call.turn(turn)
    request = call.ask(caller_text)
    answer = recorded_answer(row)
    pending = call.session.on_model_result(
        request.turn, request.attempt, list(answer.proposals), answer.reply_text
    )
    said = []
    while pending:
        effect, *pending = pending
        if isinstance(effect, Say):
            said.append(effect)
            pending += call.session.on_tokens_played(effect.text)
            pending += call.session.on_agent_speaking_off()
    return said


@pytest.mark.parametrize("row", [r for r in EXCHANGES if r["scenario"] in HEARD], ids=_row_id)
def test_each_recorded_answer_is_heard_as_the_contract_says(menu, row):
    said = heard(menu, row)
    assert not any("(" in s.text or ")" in s.text for s in said)
    accepted = ACCEPTED_ROWS.get(row["sequence"])
    if accepted is not None:
        assert [(s.kind, s.text) for s in said] == accepted.heard
        return
    expected, spoken = expected_heard(row)
    assert [s.kind for s in said] == expected
    if spoken is not None:
        assert said[0].text == spoken


def test_an_accepted_row_is_a_finding_that_only_its_pin_passes(menu):
    """Item 27 (f): a pinned row fails the grade and the heard check its
    situation's other answers meet, so the pin is what passes it, and the pins
    are the accepted narration and nothing more."""
    assert set(ACCEPTED_ROWS) == ACCEPTED_NARRATION == {177}
    by_sequence = {row["sequence"]: row for row in EXCHANGES}
    for sequence in ACCEPTED_ROWS:
        row = by_sequence[sequence]
        _, view, answer = replay(menu, row)
        assert answer_misses(row["scenario"], view, answer) is not None
        expected, _ = expected_heard(row)
        assert [s.kind for s in heard(menu, row)] != expected


ASKS_PACKAGE = (
    "Sure, I've noted your SUV. Which package would you like: exterior, interior, or full detail?"
)


@pytest.mark.parametrize(
    ("reply", "kinds"),
    [
        (None, [SpeechKind.PRICE, SpeechKind.ASK_PACKAGE]),
        (
            "Sure, I can help with that.",
            [SpeechKind.MODEL_REPLY, SpeechKind.PRICE, SpeechKind.ASK_PACKAGE],
        ),
        (ASKS_PACKAGE, [SpeechKind.MODEL_REPLY, SpeechKind.PRICE]),
        ("The caller has an SUV.", [SpeechKind.PRICE, SpeechKind.ASK_PACKAGE]),
        ("The caller has an SUV. Which package?", [SpeechKind.MODEL_REPLY, SpeechKind.PRICE]),
    ],
    ids=["no-reply", "asks-nothing", "asks", "only-removed", "removed-then-asks"],
)
def test_the_heard_expectation_follows_item_5_k_on_both_sides(menu, reply, kinds):
    # A price answer changes nothing, so its reply text is spoken (item 28 (e)).
    row = _row("price_question", [SayPrice("clay_wax")], reply)
    expected, spoken = expected_heard(row)
    assert expected == kinds
    said = heard(menu, row)
    assert [s.kind for s in said] == kinds
    if spoken is not None:
        assert said[0].text == spoken


def _replies(scenario, arm=None):
    return [
        r["outcome"]["reply"]
        for r in EXCHANGES
        if r["scenario"] == scenario and arm in (None, r["arm"])
    ]


def test_the_recorded_replies_the_rules_act_on_are_in_those_rows():
    """The ninth recorded run, the one revision 28 required, so the rows above
    exercise the rules of 6.3 and 6.4. Eleven first-turn answers wrote no
    reply. One wrote a reply that asks for the package and one a short remark
    that asks nothing. One, sequence 177, narrates in the third person: a
    finding of this run, which the operator accepted by name (item 27,
    ACCEPTED_ROWS above). Each of the three is beside set_vehicle_class, so
    since revision 29 none is spoken (item 28 (e)). Every
    production price answer wrote "Sure." and no comparison one wrote a
    reply, so the price follows a reply and follows none. All ten production
    off-menu answers wrote reply text, which the decline replaces. A price
    reply that asks and a reply that is only a note are tested in
    test_money_channel and in the heard expectation's own test above."""
    first_turn = _replies("first_turn")
    assert len(first_turn) == 14
    assert [reply for reply in first_turn if reply is not None] == [
        "Let me note that down.",
        "They said SUV, so I'll record that now.",
        "Sure, I've noted your SUV. Which package would you like: exterior, interior, or "
        "full detail?",
    ]
    assert _replies("price_question", "production") == ["Sure."] * 10
    assert _replies("price_question", "adaptive_low") == [None] * 4
    off_menu = _replies("off_menu", "production")
    assert len(off_menu) == 10
    assert all(reply is not None for reply in off_menu)


# Contract section 12 item 17 (d): the spoken production replies of the
# committed run, by sequence and text, as they were read. A new run changes these, so this
# test fails until the new run's own list is read and put here in the same
# change. This is the ninth run's list, read for revision 28 (item 26 (d)).
# Under revision 29 the eleven replies beside a change that left the quote
# incomplete are no longer on it: three at first_turn, sequence 177 among
# them, and eight at corrected_vehicle. They are on the unspoken list below.
SPOKEN_PRODUCTION_REPLIES = {
    8: "Sure.",
    10: "Sure.",
    52: "Happy to help you put a quote together. What kind of vehicle do you have?",
    54: "Happy to help with that. What kind of vehicle do you have?",
    56: (
        "I'm sorry, I can't help with opening hours on this call, but I can put together "
        "a quote for you. What kind of vehicle do you have?"
    ),
    58: (
        "I'm sorry, I can't help with opening hours on this call. I can put together a "
        "quote for you, though. What vehicle do you have?"
    ),
    60: (
        "I can't help with service area questions on this call, but I can put together a "
        "quote for you. What vehicle do you have?"
    ),
    62: (
        "I can't help with service areas on this call, but I can put together a quote for "
        "you. What vehicle do you have?"
    ),
    68: "No problem, no add-ons then.",
    70: "No problem, no add-ons then.",
    76: "Sure.",
    78: "Sure.",
    80: "Sure.",
    82: "Sure.",
    96: "Sure.",
    98: "Sure.",
    140: "Happy to help you put a quote together. What kind of vehicle do you have?",
    142: "Happy to help with that. What vehicle do you have?",
    144: (
        "I can't help with opening hours on this call, but I can put together a quote for "
        "you now. What vehicle do you have?"
    ),
    146: (
        "I can't help with opening hours on this call, but I'd be happy to put together a "
        "quote for you. What vehicle do you have?"
    ),
    148: (
        "I'm sorry, I can't help with service areas on this call, but I can put together "
        "a quote for you. What vehicle do you have?"
    ),
    150: (
        "I can't help with service areas on this call, but I can put together a quote for "
        "you. What vehicle do you have?"
    ),
    156: "No problem, no add-ons then.",
    158: "No problem, no add-ons then.",
    166: "Sure.",
    168: "Sure.",
    170: "Sure.",
    180: "Sure.",
    181: "Sure.",
    202: "Happy to help you put together a quote. What kind of vehicle do you have?",
    203: "Happy to help with that. What kind of vehicle do you have?",
    204: (
        "I can't help with opening hours on this call, but I can help you put together a "
        "quote. What vehicle do you have?"
    ),
    205: (
        "I'm sorry, I can't help with opening hours on this call. I can put together a "
        "quote for you, though. What vehicle do you have?"
    ),
    206: (
        "I can't help with service areas on this call, but I can put together a quote for "
        "you. What vehicle do you have?"
    ),
    207: (
        "I can't help with service areas on this call, but I can put together a quote for "
        "you. What vehicle do you have?"
    ),
    210: "No problem, no add-ons then.",
    211: "No problem, no add-ons then.",
    214: "Sure.",
    215: "Sure.",
    216: "Sure.",
    217: "Sure.",
    224: "Sure.",
    225: "Sure.",
    246: "Happy to help you put together a quote. What kind of vehicle do you have?",
    247: "Happy to help with that. What vehicle do you have?",
    248: (
        "I'm sorry, I can't help with opening hours on this call, but I can put together "
        "a quote for you. What kind of vehicle do you have?"
    ),
    249: (
        "I'm sorry, I can't help with opening hours on this call. I can put together a "
        "quote for you, though. What vehicle do you have?"
    ),
    250: (
        "I'm sorry, I can't help with service areas on this call, but I can put together "
        "a quote for you. What kind of vehicle do you have?"
    ),
    251: (
        "I'm sorry, I can't help with service areas on this call. I can put together a "
        "quote for you, though. What vehicle do you have?"
    ),
    254: "No problem, no add-ons then.",
    255: "No problem, no add-ons then.",
    258: "Sure.",
    259: "Sure.",
    260: "Sure.",
    261: "Sure.",
    268: "Sure.",
    269: "Sure.",
    290: "Happy to help you put together a quote. What kind of vehicle do you have?",
    291: "Happy to help with that. What vehicle do you have?",
    292: (
        "I'm sorry, I can't help with opening hours on this call, but I can put a quote "
        "together for you. What vehicle do you have?"
    ),
    293: (
        "I'm sorry, I can't help with opening hours on this call. I can put together a "
        "quote for you, though. What vehicle do you have?"
    ),
    294: (
        "I can't help with service areas on this call, but I can put together a quote for "
        "you. What kind of vehicle do you have?"
    ),
    295: (
        "I can't help with service areas on this call, but I can put together a quote for "
        "you. What vehicle do you have?"
    ),
    298: "No problem, no add-ons then.",
    299: "No problem, no add-ons then.",
    302: "Sure.",
    303: "Sure.",
    304: "Sure.",
    305: "Sure.",
}
# Item 17 (e): answers that narrate and that the operator accepted by
# sequence. Of the ninth run's, sequence 177 alone (item 27, issue 83). The
# acceptance stays the record of that run; under revision 29 its reply is
# beside a change and is not spoken, which the list test below asserts.
ACCEPTED_NARRATION = frozenset({177})
# Item 24 (d): the production answers whose reply text is not spoken, because
# a decline replaced it or a change was made beside it (6.3, revisions 24, 25
# and 29).
# fmt: off
UNSPOKEN_PRODUCTION_REPLIES = frozenset({
    2, 6, 12, 14, 26, 30, 34, 36, 40, 42, 46, 66, 74, 86, 94, 100, 102, 112, 114, 118, 122, 124,
    128, 130, 134, 154, 162, 174, 177, 182, 183, 189, 191, 193, 194, 196, 197, 198, 199, 209, 213,
    219, 221, 226, 227, 233, 235, 237, 238, 240, 241, 242, 243, 253, 257, 263, 267, 270, 271, 277,
    279, 281, 282, 285, 286, 287, 297, 301, 307,
})
# fmt: on
# The ones revision 25's rule covers and revision 24's did not: the fallback
# model's answers at package_and_add_on and package_chosen, before the add-on
# question. Eight in the ninth run.
UNSPOKEN_SINCE_REVISION_25 = frozenset({6, 66, 94, 154, 209, 253, 267, 297})
# The ninth run's two answers that narrate before the add-on question, word
# for word. The eighth run's two were item 24 (a)'s findings; under revision
# 25 such text is not spoken, so these are not findings (item 24 (d)).
NARRATED_BEFORE_THE_ADD_ON_QUESTION = {
    6: "The quote now has a vehicle class and a package, and they've already asked for pet "
    "hair removal, so I'll add both and not ask anything.",
    267: "The user chose a full package and the pet hair add-on. I'll record both.",
}


def test_the_spoken_production_replies_are_the_list_that_was_read(menu):
    spoken = {}
    for row in EXCHANGES:
        if row["arm"] != "production":
            continue
        said = [s.text for s in heard(menu, row) if s.kind is SpeechKind.MODEL_REPLY]
        if said:
            spoken[row["sequence"]] = " ".join(said)
    assert spoken == SPOKEN_PRODUCTION_REPLIES
    # Revision 29: the accepted narrating answer is beside a change, so the
    # caller no longer hears it.
    assert not ACCEPTED_NARRATION & set(SPOKEN_PRODUCTION_REPLIES)
    assert ACCEPTED_NARRATION <= UNSPOKEN_PRODUCTION_REPLIES


def test_the_unspoken_production_replies_are_the_list_that_was_read(menu):
    unspoken = set()
    for row in EXCHANGES:
        if row["arm"] != "production" or not row["outcome"]["reply"]:
            continue
        if not [s for s in heard(menu, row) if s.kind is SpeechKind.MODEL_REPLY]:
            unspoken.add(row["sequence"])
    assert unspoken == UNSPOKEN_PRODUCTION_REPLIES
    assert unspoken >= UNSPOKEN_SINCE_REVISION_25
    by_sequence = {row["sequence"]: row for row in EXCHANGES}
    assert {
        (by_sequence[n]["scenario"], by_sequence[n]["model"]) for n in UNSPOKEN_SINCE_REVISION_25
    } == {("package_and_add_on", "claude-sonnet-5-5"), ("package_chosen", "claude-sonnet-5-5")}


@pytest.mark.parametrize("sequence", sorted(NARRATED_BEFORE_THE_ADD_ON_QUESTION))
def test_the_ninth_runs_narrating_answers_are_not_heard(menu, sequence):
    """Item 24 (a) and (d): the caller hears the add-on question and nothing
    of the reply."""
    [row] = [r for r in EXCHANGES if r["sequence"] == sequence]
    assert row["outcome"]["reply"] == NARRATED_BEFORE_THE_ADD_ON_QUESTION[sequence]
    assert (row["scenario"], row["model"], row["arm"]) == (
        "package_and_add_on",
        "claude-sonnet-5-5",
        "production",
    )
    said = heard(menu, row)
    assert [s.kind for s in said] == [SpeechKind.ASK_ADD_ONS]
    # 26 (e): the acknowledgement names pet hair removal; the offer does not.
    acknowledged, offered = said[0].text.split(" We also offer ")
    assert acknowledged == "Got it, the full detail for your SUV, with pet hair removal."
    assert "pet hair" not in offered.lower()
