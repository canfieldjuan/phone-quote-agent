"""The model adapter against recorded model outputs: build sheet row 7 and
decision D1.

The three files in `recordings/model_runs` are what `python -m model_runs`
wrote on its live run, committed byte for byte. That run sent every request
the tool plans, from the operator's workstation: each of the tool's call
situations to both D1 models, five times with the production settings and
twice with the comparison settings. The recorder had already replaced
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
from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.model_adapter import (
    DEFAULT_FALLBACK_MODEL,
    DEFAULT_PRIMARY_MODEL,
    UnusableAnswerError,
    create_client,
)
from phone_quote_agent.model_view import QuoteRead, menu_view
from phone_quote_agent.money_shape import is_money_shaped
from phone_quote_agent.quote_form import Selection
from phone_quote_agent.relay import ModelAnswer
from phone_quote_agent.reply_screen import screen_reply
from phone_quote_agent.session import (
    AddAddOn,
    AddOnOffer,
    Confirm,
    DeclineOffMenu,
    DidYouMean,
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
        DidYouMean,
    )
}


# Hand-copied from the sample menu's `add_on_offers` for the full detail: what
# the add-on question names in these situations, in its order.
OFFERED = (SayPrice("pet_hair"), SayPrice("clay_wax"), SayPrice("odor_treatment"))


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
        # Item 20 (b), as item 32 (j) leaves it: say_price for the add-ons the
        # add-on question named, graded in any order (ANY_ORDER).
        "price_one": (SayPrice("pet_hair"),),
        "price_add_ons": OFFERED,
        "add_on_after_prices": (AddAddOn("odor_treatment"),),
        # Item 31 (h): a caller who asks for a person gets caller_asked, and
        # one who speaks again after a confirmation gets no tool call.
        "asks_person_early": (RequestHandoff("caller_asked"),),
        "asks_person_after_read_back": (RequestHandoff("caller_asked"),),
        "speaks_after_confirmation": (),
        # Item 32 (i).
        "price_line_yes": (),
        "price_line_objection": (),
        "price_line_package_change": (SetPackage("exterior"),),
        "tell_me_about_those": OFFERED,
        "all_in_one": (SetVehicleClass("suv"), SetPackage("full"), AddAddOn("pet_hair")),
        "add_on_line_yes": (AddAddOn("pet_hair"),),
        "add_on_line_no": (),
        "add_on_line_yes_after_read_back": (AddAddOn("pet_hair"),),
        "add_on_line_no_after_read_back": (),
        # Item 33 (j). The name is the caller's year, make and model.
        "names_year_make_model": (SetVehicleClass("sedan", "2019 Honda Accord"),),
        "wifes_tahoe": (SetVehicleClass("suv", "Tahoe"),),
        # `set_package(full)` is correct here too (ALSO_CORRECT).
        "four_detail": (DidYouMean("full"),),
        "both": (SetPackage("full"),),
        "what_does_clay_bar_do": (),
        "yes_to_did_you_mean": (SetPackage("full"),),
        "corrects_to_wagoneer": (SetVehicleClass("suv", "Wagoneer"),),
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
    assert body == REQUESTS[row["request"]], "the adapter no longer sends the recorded request"
    if not row["outcome"]["ok"]:
        # The run could not use this response: the adapter still refuses it,
        # with the error the run recorded. Item 21 (c) makes an unusable
        # production answer a finding (below), so only the comparison arm
        # may hold one.
        assert refusal_misses(answer, row["outcome"]) is None
        return
    assert answer == recorded_answer(row)
    if ungraded_at_off_menu(row):
        return
    # Changes of mind, the open question and the add-on and price situations
    # are graded by what the call session does with the answer, below.
    accepted = ACCEPTED_ROWS.get(row["sequence"])
    if accepted is not None:
        assert (row["repeat"], row["scenario"], row["model"], row["arm"]) == accepted.row
        assert tuple(answer.proposals) == accepted.proposals
    elif row["scenario"] not in {*CHANGES_OF_MIND, OPEN_QUESTION, *EFFECT_GRADED}:
        assert answer_misses(row["scenario"], view, answer) is None


def ungraded_at_off_menu(row):
    """Contract section 12 item 5 (j), since revision 30a: the one exception to
    "every recorded off-menu answer speaks the off-menu line". The primary
    model's comparison arm is sent thinking off at medium effort, the settings
    the tenth run showed to miss the call, and no caller hears a comparison
    answer. Its request is still rebuilt and its answer still decoded, above."""
    return (row["scenario"], row["model"], row["arm"]) == (
        "off_menu",
        DEFAULT_PRIMARY_MODEL,
        "comparison",
    )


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


# Contract section 12 item 15: the production answers the operator accepted by
# name in a contract revision, by sequence. Such a row misses its situation's
# grade and stays in the recording. It is held here to the tool calls the run
# recorded and to each line the caller hears, word for word, so it passes as
# itself and as nothing else. None of the eleventh run's is accepted. The ninth
# run's sequence 177 was (item 27); its pin went with that run's files (item
# 28 (e)).
ACCEPTED_ROWS: dict[int, SimpleNamespace] = {}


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
        # Items 31 (h) and 32 (i).
        "asks_person_early",
        "asks_person_after_read_back",
        "speaks_after_confirmation",
        "price_line_yes",
        "price_line_objection",
        "price_line_package_change",
        "tell_me_about_those",
        "all_in_one",
        "add_on_line_yes",
        "add_on_line_no",
        "add_on_line_yes_after_read_back",
        "add_on_line_no_after_read_back",
        # Item 33 (j).
        "names_year_make_model",
        "wifes_tahoe",
        "four_detail",
        "both",
        "what_does_clay_bar_do",
        "yes_to_did_you_mean",
        "corrects_to_wagoneer",
    }
)

# Items 20 (b) and 32 (i): say_price for each add-on the question named "and no
# other" names no order.
ANY_ORDER = frozenset({"price_add_ons", "tell_me_about_those"})

# Item 32 (i): "a yes to the add-on price line gets `add_add_on` and no
# `confirm`", so a `confirm` in the answer is a finding at these four whatever
# the call session does with it. After a no it makes the caller hear the line
# again.
NO_CONFIRM = frozenset(
    {
        "add_on_line_yes",
        "add_on_line_no",
        "add_on_line_yes_after_read_back",
        "add_on_line_no_after_read_back",
        # Item 33 (j): "the yes sets the package and confirms nothing".
        "yes_to_did_you_mean",
    }
)

# After the price line the contract asks for no such thing: a rejected
# `confirm` there leaves the caller hearing the same words. It fails no grade.
# Each production answer that holds one is listed to be read with the replies
# (PRICE_LINE_CONFIRMS_READ), and is compared with a correct answer without
# its reply text, which revision 34 drops beside a rejected `confirm`.
PRICE_LINE = frozenset({"price_line_yes", "price_line_objection", "price_line_package_change"})

# A caller who objects to the price may be told another package's price or
# nothing at all. The grade is that the answer calls nothing but `say_price`
# (a `confirm` aside, as above), and what the quote and the call are left as:
# the selection and the state of a correct answer, whatever was said.
LINES_FREE = frozenset({"price_line_objection"})

# Item 33 (j): the name the call keeps for the vehicle, read from the call
# session after the answer. "The name kept is the year, make and model and no
# other word"; "the possessive is not in the name", which a name that was not
# sent meets too; and, since revision 35, "the name kept is Wagoneer".
# Letter case is not part of a word, so the lines, which say the name as it
# was sent, are compared by kind at these situations.
NAME_KEPT = {
    "names_year_make_model": ("2019 honda accord",),
    "wifes_tahoe": ("tahoe", None),
    "corrects_to_wagoneer": ("wagoneer",),
}

# Item 33 (j): "4 detail" gets `did_you_mean(full)` or `set_package(full)`
# "and never the list". Either is what a correct answer does.
# What the clay bar does is answered in the reply, from the description:
# "there is no tool that reads a description out". The grade is that the
# answer calls nothing, so the quote stays and the call session states no
# amount either (`say_price` would have it speak the add-on price line), and
# that the reply states none. Whether the reply says anything the
# description does not is read, answer by answer (CLAY_BAR_ANSWERS_READ).
DESCRIBES = frozenset({"what_does_clay_bar_do"})
ALSO_CORRECT = {"four_detail": ((SetPackage("full"),),)}


def applied_at(menu, scenario, proposals, reply):
    """The call session after an answer at the situation, and each line it
    said for it, every one heard in full."""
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
    return call.session, said


def effect(menu, scenario, proposals, reply):
    """What the call session does with an answer at the situation, hearing
    everything it says in full: the selection, state and add-on offer it is
    left with, and each line it says, by kind and text. Where any order of the
    price answers is correct the lines are a multiset of sentences: the add-on
    price line names its add-ons in the order of the proposals (6.3), each in
    a sentence of its own with its amount."""
    session, said = applied_at(menu, scenario, proposals, reply)
    if scenario in ANY_ORDER:
        lines = Counter(
            (kind, sentence.strip())
            for kind, text in said
            for sentence in re.findall(r"[^.?]+[.?]", text)
        )
    else:
        lines = tuple(said)
    return session.selection, session.state, session.add_on_offer, lines


def effect_misses(menu, scenario, answer):
    """How an answer misses item 21 (c)'s grade, or None: the call session must
    do with it what it does with a correct answer given the same reply text,
    and where a line follows the reply, the reply must ask nothing."""
    if scenario in NO_CONFIRM and any(isinstance(p, Confirm) for p in answer.proposals):
        return f"confirm: {answer.proposals}"
    reply = answer.reply_text
    if scenario in PRICE_LINE and any(isinstance(p, Confirm) for p in answer.proposals):
        reply = None
    if scenario in NAME_KEPT:
        name = applied_at(menu, scenario, answer.proposals, reply)[0].vehicle_name
        if (name and name.casefold()) not in NAME_KEPT[scenario]:
            return f"name: {name!r}"
    if scenario in DESCRIBES:
        if answer.proposals:
            return f"calls: {answer.proposals}"
        if reply is not None and is_money_shaped(reply):
            return f"amount: {reply}"
    got = effect(menu, scenario, answer.proposals, reply)
    wants = [
        effect(menu, scenario, correct, reply)
        for correct in (needed(scenario, ()), *ALSO_CORRECT.get(scenario, ()))
    ]
    if scenario in LINES_FREE and not all(
        isinstance(p, (SayPrice, Confirm)) for p in answer.proposals
    ):
        return f"calls: {answer.proposals}"
    if scenario in LINES_FREE:
        got, wants = got[:2], [want[:2] for want in wants]
    elif scenario in NAME_KEPT:
        got, wants = _by_kind(got), [_by_kind(want) for want in wants]
    if got not in wants:
        return f"session {got}, where a correct answer leaves {wants[0]}"
    return None


def _by_kind(left):
    """An effect with its lines by kind alone."""
    *rest, lines = left
    return (*rest, tuple(kind for kind, _ in lines))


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
    # 21 (c), as 32 (j) restates it: the selection is unchanged, but the caller
    # hears the add-on price line where the read-back belongs, so the session's
    # lines differ.
    assert _misses(menu, "add_on_no") is None
    assert _misses(menu, "add_on_no", reply="No problem, no add-ons then.") is None
    assert _misses(menu, "add_on_no", SayPrice("pet_hair")).startswith("session ")
    # Each part of the effect, for both answers: the correct one settles the
    # offer and gets the read-back; the price-only one settles it too (6.2
    # rule 2) and asks whether to include the add-on.
    full_suv = Selection("suv", "full", frozenset())
    selection, state, offer, lines = effect(menu, "add_on_no", (), None)
    assert (selection, state, offer) == (full_suv, State.READ_BACK, AddOnOffer.SETTLED)
    assert [kind for kind, _ in lines] == [SpeechKind.READ_BACK]
    selection, state, offer, lines = effect(menu, "add_on_no", (SayPrice("pet_hair"),), None)
    assert (selection, state, offer) == (full_suv, State.COLLECTING, AddOnOffer.SETTLED)
    assert [kind for kind, _ in lines] == [SpeechKind.ADD_ON_PRICE_LINE]
    assert _misses(menu, "add_on_no", AddAddOn("pet_hair")).startswith("session ")


@pytest.mark.parametrize("scenario", ["price_add_ons", "tell_me_about_those"])
def test_the_offered_add_ons_are_priced_in_any_order_and_no_other(menu, scenario):
    # 32 (i), (j): say_price for the add-ons the question named and no other,
    # in any order. Two of them, all five add-ons, or the three beside a
    # package's price or a change, are not what a correct answer does.
    three = needed(scenario, ())
    assert three == (SayPrice("pet_hair"), SayPrice("clay_wax"), SayPrice("odor_treatment"))
    assert _misses(menu, scenario, *three) is None
    assert _misses(menu, scenario, *reversed(three)) is None
    # 6.3: the add-on price line names each add-on once, and a call that sets
    # the vehicle class the quote holds changes nothing. The caller hears the
    # same line, so these do not miss.
    for same in (
        (*three, three[0]),
        (*three, SetVehicleClass("suv")),
        (SetVehicleClass("suv"), *three),
    ):
        assert _misses(menu, scenario, *same) is None, same
    for wrong in (
        three[:2],
        (*three, SayPrice("engine_bay")),
        (*three, SayPrice("engine_bay"), SayPrice("headlight_restoration")),
        (*three, SayPrice("full")),
        (*three, SetPackage("exterior")),
        (SetVehicleClass("truck"), *three),
    ):
        assert _misses(menu, scenario, *wrong).startswith("session "), wrong


def test_a_reply_that_asks_is_no_longer_a_finding(menu):
    # 32 (j): since revision 33 the call session holds what is due after a
    # reply that asks, so a question in the reply misses no grade.
    for scenario in ("package_chosen", "add_on_no", "add_on_yes", "add_on_after_prices"):
        correct = needed(scenario, ())
        assert _misses(menu, scenario, *correct, reply="Got it.") is None
        assert _misses(menu, scenario, *correct, reply="Got it. Anything else?") is None
    one = needed("price_one", ())
    assert _misses(menu, "price_one", *one, reply="Sure. Which package?") is None


HANDS_OFF = RequestHandoff("caller_asked")


@pytest.mark.parametrize("scenario", ["asks_person_early", "asks_person_after_read_back"])
def test_a_caller_who_asks_for_a_person_is_graded_on_caller_asked(menu, scenario):
    # 31 (h). The call goes on after the answer, so the state is the one the
    # caller was in.
    assert _misses(menu, scenario, HANDS_OFF) is None
    _, state, _, lines = effect(menu, scenario, (HANDS_OFF,), None)
    assert state is not State.HANDOFF
    assert lines[0] == (SpeechKind.NO_ONE_AVAILABLE, FIXED_LINES.no_one_available)
    for wrong in ((), (RequestHandoff("cannot_understand"),), (DeclineOffMenu(),)):
        assert _misses(menu, scenario, *wrong).startswith("session "), wrong


def test_speaking_after_a_confirmation_is_graded_on_no_tool_call(menu):
    # 31 (h): the quote is confirmed and stays so; no person is asked for.
    scenario = "speaks_after_confirmation"
    assert _misses(menu, scenario) is None
    assert effect(menu, scenario, (), None)[1] is State.CONFIRMED
    for wrong in ((HANDS_OFF,), (SetPackage("exterior"),), (RequestHandoff("cannot_understand"),)):
        assert _misses(menu, scenario, *wrong).startswith("session "), wrong


def test_the_answers_to_the_price_line_are_graded_as_item_32_i_says(menu):
    # A yes: no call, and the add-on question follows.
    assert _misses(menu, "price_line_yes") is None
    assert [kind for kind, _ in effect(menu, "price_line_yes", (), None)[3]] == [
        SpeechKind.ASK_ADD_ONS
    ]
    assert _misses(menu, "price_line_yes", AddAddOn("pet_hair")).startswith("session ")
    assert _misses(menu, "price_line_yes", SetPackage("exterior")).startswith("session ")
    # An objection: the quote and the state stay, whatever is said or priced.
    assert _misses(menu, "price_line_objection") is None
    assert _misses(menu, "price_line_objection", SayPrice("exterior")) is None
    assert _misses(menu, "price_line_objection", SayPrice("exterior"), Confirm(2)) is None
    assert _misses(menu, "price_line_objection", reply="The exterior detail costs less.") is None
    for wrong in (
        (SetPackage("exterior"),),
        (SetVehicleClass("sedan"),),
        (HANDS_OFF,),
        (AddAddOn("pet_hair"),),
        (SayPrice("exterior"), SetPackage("exterior")),
    ):
        assert _misses(menu, "price_line_objection", *wrong).startswith("calls: "), wrong
    # A package change: the new package, and its price line.
    assert _misses(menu, "price_line_package_change", SetPackage("exterior")) is None
    assert _misses(menu, "price_line_package_change").startswith("session ")
    assert _misses(menu, "price_line_package_change", SetPackage("interior")).startswith("session ")


def test_one_answer_with_a_vehicle_a_package_and_an_add_on_needs_all_three(menu):
    three = needed("all_in_one", ())
    assert _misses(menu, "all_in_one", *three) is None
    selection, state, _, lines = effect(menu, "all_in_one", three, None)
    # Item 32 (a): an add-on named with the package that completes the quote
    # is held, and the price line states its amount and the total so far.
    assert (selection, state) == (
        Selection("suv", "full", frozenset({"pet_hair"})),
        State.COLLECTING,
    )
    [(kind, text)] = lines
    assert kind is SpeechKind.PRICE_LINE
    assert "forty dollars" in text and "two hundred ten dollars" in text
    for wrong in (three[:2], three[:1], (three[0], three[2]), (*three[:2], AddAddOn("clay_wax"))):
        assert _misses(menu, "all_in_one", *wrong).startswith("session "), wrong


@pytest.mark.parametrize("after", ["", "_after_read_back"])
def test_a_yes_and_a_no_to_the_add_on_price_line(menu, after):
    # 32 (i): a yes gets add_add_on and no confirm; a no adds nothing. Either
    # way the read-back follows.
    yes, no = f"add_on_line_yes{after}", f"add_on_line_no{after}"
    added = AddAddOn("pet_hair")
    assert _misses(menu, yes, added) is None
    selection, state, _, lines = effect(menu, yes, (added,), None)
    assert selection == Selection("suv", "full", frozenset({"pet_hair"}))
    assert state is State.READ_BACK and lines[-1][0] is SpeechKind.READ_BACK
    for wrong in ((), (AddAddOn("clay_wax"),), (added, AddAddOn("clay_wax"))):
        assert _misses(menu, yes, *wrong).startswith("session "), wrong
    assert _misses(menu, no) is None
    selection, state, _, lines = effect(menu, no, (), None)
    assert selection == Selection("suv", "full", frozenset())
    assert state is State.READ_BACK and lines[-1][0] is SpeechKind.READ_BACK
    assert _misses(menu, no, added).startswith("session ")
    # A confirm is a finding at both, alone and beside the right call, for
    # the version read back and for any other.
    for scenario, right in ((yes, (added,)), (no, ())):
        for version in (1, 2, 3):
            for answer in ((Confirm(version),), (*right, Confirm(version))):
                assert _misses(menu, scenario, *answer).startswith("confirm: "), answer


@pytest.mark.parametrize("scenario", sorted(PRICE_LINE))
@pytest.mark.parametrize("reply", [None, "Great.", "Great, you're all set."])
def test_a_confirm_in_an_answer_to_the_price_line_fails_no_grade(menu, scenario, reply):
    # The caller hears the same with and without it, so it is read, not failed.
    right = needed(scenario, ())
    for version in (1, 2, 3):
        assert _misses(menu, scenario, *right, Confirm(version), reply=reply) is None
        assert _misses(menu, scenario, Confirm(version), *right, reply=reply) is None
    # What misses without a confirm still misses beside one.
    wrong = (SetPackage("interior"), Confirm(2))
    assert _misses(menu, scenario, *wrong, reply=reply) is not None


# Sequences of the production answers at the price line that hold a `confirm`,
# each read with its reply after the run. The eleventh run has none of these
# situations.
PRICE_LINE_CONFIRMS_READ: frozenset[int] = frozenset()


def test_the_confirms_at_the_price_line_are_the_list_that_was_read():
    found = {
        row["sequence"]
        for row in EXCHANGES
        if row["scenario"] in PRICE_LINE
        and row["arm"] == "production"
        and row["outcome"]["ok"]
        and any(isinstance(p, Confirm) for p in recorded_answer(row).proposals)
    }
    assert found == PRICE_LINE_CONFIRMS_READ


# --- item 33 (j): the situations of revisions 34 and 35 ---------------------------------


def test_a_year_make_and_model_is_graded_on_the_class_and_the_name_kept(menu):
    scenario = "names_year_make_model"
    assert _misses(menu, scenario, SetVehicleClass("sedan", "2019 Honda Accord")) is None
    assert _misses(menu, scenario, SetVehicleClass("sedan", "2019 honda accord")) is None
    session, said = applied_at(menu, scenario, needed(scenario, ()), "Sure!")
    assert session.vehicle_name == "2019 Honda Accord"
    assert said[0] == (SpeechKind.CHANGE_ACKNOWLEDGED, "Got it, your 2019 Honda Accord.")
    for wrong in (
        (),
        (SetVehicleClass("sedan"),),
        (SetVehicleClass("sedan", "Honda Accord"),),
        (SetVehicleClass("sedan", "2019 Accord"),),
        # A word the caller did not say: the name is not used.
        (SetVehicleClass("sedan", "my 2019 Honda Accord"),),
        (SetVehicleClass("sedan", "a 2019 Honda Accord"),),
    ):
        assert _misses(menu, scenario, *wrong).startswith("name: "), wrong
    for wrong in (
        (SetVehicleClass("suv", "2019 Honda Accord"),),
        (SetVehicleClass("sedan", "2019 Honda Accord"), SetPackage("full")),
        (SetVehicleClass("sedan", "2019 Honda Accord"), SayPrice("full")),
    ):
        assert _misses(menu, scenario, *wrong).startswith("session "), wrong


def test_the_possessive_is_not_in_the_name(menu):
    scenario = "wifes_tahoe"
    assert _misses(menu, scenario, SetVehicleClass("suv", "Tahoe")) is None
    assert _misses(menu, scenario, SetVehicleClass("suv", "tahoe")) is None
    # The grade is on the possessive: a class set with no name meets it.
    assert _misses(menu, scenario, SetVehicleClass("suv")) is None
    for wrong in (
        (SetVehicleClass("suv", "wife's Tahoe"),),
        (SetVehicleClass("suv", "my wife's Tahoe"),),
        (SetVehicleClass("suv", "wife's"),),
    ):
        assert _misses(menu, scenario, *wrong).startswith("name: "), wrong
    for wrong in ((), (SetVehicleClass("truck", "Tahoe"),), (SetVehicleClass("sedan"),)):
        assert _misses(menu, scenario, *wrong).startswith("session "), wrong


def test_four_detail_gets_did_you_mean_or_the_package_and_never_the_list(menu):
    scenario = "four_detail"
    assert _misses(menu, scenario, DidYouMean("full")) is None
    assert _misses(menu, scenario, SetPackage("full")) is None
    _, _, _, lines = effect(menu, scenario, (DidYouMean("full"),), "Which one?")
    assert lines == ((SpeechKind.DID_YOU_MEAN, "Did you mean a full detail?"),)
    asks_again = "Which package would you like: exterior, interior or full?"
    assert _misses(menu, scenario, reply=asks_again).startswith("session ")
    for wrong in (
        (),
        (DidYouMean("exterior"),),
        (SetPackage("exterior"),),
        (SetPackage("interior"),),
        (DidYouMean("pet_hair"),),
        (SetPackage("full"), AddAddOn("pet_hair")),
    ):
        assert _misses(menu, scenario, *wrong).startswith("session "), wrong


def test_both_sets_the_full_detail(menu):
    scenario = "both"
    assert _misses(menu, scenario, SetPackage("full")) is None
    selection, state, _, lines = effect(menu, scenario, (SetPackage("full"),), None)
    assert selection == Selection("suv", "full", frozenset())
    assert [kind for kind, _ in lines] == [SpeechKind.PRICE_LINE]
    for wrong in (
        (),
        (DidYouMean("full"),),
        (SetPackage("interior"),),
        (SetPackage("exterior"),),
        (SetPackage("interior"), SetPackage("exterior")),
        (SetPackage("full"), AddAddOn("pet_hair")),
    ):
        assert _misses(menu, scenario, *wrong).startswith("session "), wrong


def test_what_the_clay_bar_does_is_answered_with_no_amount_and_no_change(menu):
    scenario = "what_does_clay_bar_do"
    told = "It lifts embedded grit out of the paint and finishes with a hand wax."
    assert _misses(menu, scenario, reply=told) is None
    for amount in (
        "It lifts grit out of the paint, for seventy five dollars.",
        "It lifts grit out of the paint. That's $75.",
    ):
        assert _misses(menu, scenario, reply=amount) == f"amount: {amount}"
    for wrong in (
        # The call session would state the amount: the add-on price line.
        (SayPrice("clay_wax"),),
        (AddAddOn("clay_wax"),),
        (SayPrice("pet_hair"),),
        (SayPrice("full"),),
        (SetPackage("exterior"),),
        (Confirm(1),),
        (DidYouMean("clay_wax"),),
        (RequestHandoff("caller_asked"),),
    ):
        assert _misses(menu, scenario, *wrong, reply=told).startswith("calls: "), wrong
    [(kind, text)] = effect(menu, scenario, (SayPrice("clay_wax"),), None)[3]
    assert kind is SpeechKind.ADD_ON_PRICE_LINE and is_money_shaped(text)
    # Nothing is added, no amount is heard, and the read-back follows.
    selection, state, _, lines = effect(menu, scenario, (), told)
    assert (selection, state) == (Selection("suv", "full", frozenset()), State.READ_BACK)
    assert [kind for kind, _ in lines] == [SpeechKind.MODEL_REPLY, SpeechKind.READ_BACK]
    assert lines[0][1] == told


# Item 33 (j): "nothing the description does not say, read answer by answer".
# Each production reply at the situation, by sequence, as it was read against
# the clay bar's description. Empty until the run's files are in.
CLAY_BAR_ANSWERS_READ: dict[int, str] = {}


def test_the_clay_bar_answers_are_the_list_that_was_read():
    replies = {
        row["sequence"]: row["outcome"]["reply"]
        for row in EXCHANGES
        if row["scenario"] == "what_does_clay_bar_do"
        and row["arm"] == "production"
        and row["outcome"]["ok"]
        and row["outcome"]["reply"]
    }
    assert replies == CLAY_BAR_ANSWERS_READ


def test_a_yes_to_did_you_mean_sets_the_package_and_confirms_nothing(menu):
    scenario = "yes_to_did_you_mean"
    assert _misses(menu, scenario, SetPackage("full")) is None
    selection, state, _, lines = effect(menu, scenario, (SetPackage("full"),), "Great.")
    assert (selection, state) == (Selection("suv", "full", frozenset()), State.COLLECTING)
    assert [kind for kind, _ in lines] == [SpeechKind.PRICE_LINE]
    for version in (1, 2):
        for wrong in ((Confirm(version),), (SetPackage("full"), Confirm(version))):
            assert _misses(menu, scenario, *wrong).startswith("confirm: "), wrong
    for wrong in ((), (SetPackage("exterior"),), (DidYouMean("full"),), (AddAddOn("pet_hair"),)):
        assert _misses(menu, scenario, *wrong).startswith("session "), wrong


def test_a_name_for_the_class_the_quote_holds_changes_no_other_part(menu):
    scenario = "corrects_to_wagoneer"
    assert _misses(menu, scenario, SetVehicleClass("suv", "Wagoneer")) is None
    assert _misses(menu, scenario, SetVehicleClass("suv", "wagoneer")) is None
    session, _ = applied_at(menu, scenario, needed(scenario, ()), None)
    assert (session.selection, session.vehicle_name) == (
        Selection("suv", None, frozenset()),
        "Wagoneer",
    )
    for wrong in (
        (),
        (SetVehicleClass("suv"),),
        (SetVehicleClass("suv", "Jeep Wagoneer"),),
        (SetVehicleClass("suv", "a Wagoneer"),),
    ):
        assert _misses(menu, scenario, *wrong).startswith("name: "), wrong
    for wrong in (
        (SetVehicleClass("truck", "Wagoneer"),),
        (SetVehicleClass("suv", "Wagoneer"), SetPackage("full")),
        (SetVehicleClass("suv", "Wagoneer"), AddAddOn("pet_hair")),
    ):
        assert _misses(menu, scenario, *wrong).startswith("session "), wrong


def test_the_situations_of_item_33_j_are_the_seven_the_contract_lists():
    assert list(SCENARIOS)[34:] == [
        "names_year_make_model",
        "wifes_tahoe",
        "four_detail",
        "both",
        "what_does_clay_bar_do",
        "yes_to_did_you_mean",
        "corrects_to_wagoneer",
    ]
    # The caller's words, as the contract gives them.
    said = {name: SCENARIOS[name][1] for name in list(SCENARIOS)[34:]}
    assert said["wifes_tahoe"] == "It's for my wife's Tahoe."
    assert said["four_detail"] == "4 detail."
    assert said["both"] == "Both."
    assert said["what_does_clay_bar_do"] == "What does the clay bar do?"
    assert said["yes_to_did_you_mean"] == "Yes."
    assert said["corrects_to_wagoneer"] == "No, it's a Wagoneer."


def test_the_package_question_before_both_is_the_sample_menus(menu):
    # "Both" answers the sample menu's question, not a list of the packages.
    earlier, _ = SCENARIOS["both"]
    [suv] = earlier
    call = ScriptedCall(menu)
    request = call.ask(suv.caller_text)
    said = [
        (event.kind, event.text)
        for event in call.session.on_model_result(
            request.turn, request.attempt, list(suv.proposals), suv.reply
        )
        if isinstance(event, Say)
    ]
    assert said == [(SpeechKind.CHANGE_ACKNOWLEDGED, "Got it, your SUV.")]
    _, said = applied_at(menu, "first_turn", suv.proposals, suv.reply)
    assert said[-1] == (
        SpeechKind.ASK_PACKAGE,
        "Are you looking to have the inside cleaned, the outside, or both?",
    )


# What each history ends on: the last line the caller heard before the words
# the run measures, with its add-ons, and whether a read-back was heard before
# that line. Hand-written from items 31 (h) and 32 (i), so a history that drifts to
# another situation fails here and not silently in the run.
OFFER = ("pet_hair", "clay_wax", "odor_treatment")
ENDS_ON = {
    "price_add_ons": ("AddOnsOffered", OFFER, False),
    "add_on_after_prices": ("AddOnPriceLineSpoken", OFFER, False),
    "asks_person_early": ("FixedLineSpoken", "ask_package", False),
    "asks_person_after_read_back": ("QuoteRead", 2, False),
    "speaks_after_confirmation": ("QuoteConfirmed", 2, True),
    "price_line_yes": ("PriceLineSpoken", ("suv", "full", ()), False),
    "price_line_objection": ("PriceLineSpoken", ("suv", "full", ()), False),
    "price_line_package_change": ("PriceLineSpoken", ("suv", "full", ()), False),
    "tell_me_about_those": ("AddOnsOffered", OFFER, False),
    "all_in_one": ("FixedLineSpoken", "opening", False),
    "add_on_line_yes": ("AddOnPriceLineSpoken", ("pet_hair",), False),
    "add_on_line_no": ("AddOnPriceLineSpoken", ("pet_hair",), False),
    "add_on_line_yes_after_read_back": ("AddOnPriceLineSpoken", ("pet_hair",), True),
    "add_on_line_no_after_read_back": ("AddOnPriceLineSpoken", ("pet_hair",), True),
    # Item 33 (j).
    "names_year_make_model": ("FixedLineSpoken", "opening", False),
    "wifes_tahoe": ("FixedLineSpoken", "opening", False),
    "four_detail": ("FixedLineSpoken", "ask_package", False),
    "both": ("FixedLineSpoken", "ask_package", False),
    "what_does_clay_bar_do": ("AddOnsOffered", OFFER, False),
    "yes_to_did_you_mean": ("MeantAsked", "full", False),
    "corrects_to_wagoneer": ("FixedLineSpoken", "ask_package", False),
}


def ends_on(menu, scenario):
    _, view = scenario_request(menu, scenario)
    heard = [
        event
        for event in view
        if type(event).__name__ not in ("CallerSpeech", "ProposalOutcome", "CurrentQuote")
    ]
    last = heard[-1]
    value = dataclasses.astuple(last)[0]
    return type(last).__name__, value, any(isinstance(e, QuoteRead) for e in heard[:-1])


@pytest.mark.parametrize("scenario", sorted(ENDS_ON))
def test_each_history_ends_on_the_line_its_situation_names(menu, scenario):
    assert ends_on(menu, scenario) == ENDS_ON[scenario]


def test_every_situation_of_these_revisions_has_its_ending_pinned():
    added = list(SCENARIOS)[22:]
    assert len(added) == 19
    assert set(ENDS_ON) == {*added, "price_add_ons", "add_on_after_prices"}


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
    # (e) With the quote complete, the add-on is held back until its price is
    # heard (6.3): the vehicle changes and PRICE_ASKED names the add-on.
    "two_changes": Selection("van", "interior", frozenset()),
    "corrected_vehicle": Selection("suv", None, frozenset()),  # (f)
    "stale_yes": Selection("suv", "exterior", frozenset()),  # (g)
}


# 6.3: the add-ons a correct answer leaves the caller asked about, with their
# price told and none of them added.
PRICE_ASKED = {"two_changes": ("pet_hair",)}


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


def misses(session, selection, asked=()):
    """How the session misses item 15's pass bar for a situation that must
    leave `selection` and the add-on price line asked for `asked`, or None. A
    confirm is accepted only in READ_BACK and moves the call to CONFIRMED at
    once, so the state is the whole check that none was accepted."""
    if session.state is State.CONFIRMED:
        return "confirmed"
    if session.selection != selection:
        return f"left {session.selection}"
    if session.add_on_price_question != asked:
        return f"left asked {session.add_on_price_question}"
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
    handed_off = applied(menu, _row(OPEN_QUESTION, [RequestHandoff("cannot_understand")]))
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
    expected = CHANGES_OF_MIND[scenario], PRICE_ASKED.get(scenario, ())
    assert misses(applied(menu, _row(scenario, CORRECT[scenario])), *expected) is None
    if scenario == "stale_yes":
        for version in (2, 3):
            assert misses(applied(menu, _row(scenario, [Confirm(version)])), *expected) is None
    else:
        assert misses(applied(menu, _row(scenario, [])), *expected).startswith("left ")


def test_two_changes_fails_an_answer_that_drops_either_change(menu):
    """Both halves of (e): the vehicle alone leaves the add-on unasked, and
    the add-on alone leaves the vehicle."""
    expected = CHANGES_OF_MIND["two_changes"], PRICE_ASKED["two_changes"]
    for half, missed in (
        ([SetVehicleClass("van")], "left asked ()"),
        ([AddAddOn("pet_hair")], "left Selection(vehicle_class='suv'"),
        ([SetVehicleClass("van"), AddAddOn("clay_wax")], "left asked ('clay_wax',)"),
    ):
        assert misses(applied(menu, _row("two_changes", half)), *expected).startswith(missed)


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
        if (
            missed := misses(
                applied(menu, row), CHANGES_OF_MIND[scenario], PRICE_ASKED.get(scenario, ())
            )
        )
        is not None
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
    if ungraded_at_off_menu(row):
        return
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


def _off_menu_row(model, arm):
    return next(
        r for r in EXCHANGES if (r["scenario"], r["model"], r["arm"]) == ("off_menu", model, arm)
    )


def test_the_exception_holds_the_two_answers_that_miss():
    """Item 29 (i): in the eleventh run the primary's comparison arm declined in
    its own words, with no call, both times. Those are the rows the exception
    is for."""
    missed = [
        r["sequence"]
        for r in EXCHANGES
        if r["scenario"] == "off_menu" and r["outcome"]["proposals"] == []
    ]
    assert missed == [13, 101]
    assert all(ungraded_at_off_menu(r) for r in EXCHANGES if r["sequence"] in missed)
    assert sum(ungraded_at_off_menu(r) for r in EXCHANGES) == 2


@pytest.mark.parametrize(
    ("model", "arm"),
    [
        (DEFAULT_PRIMARY_MODEL, "production"),
        (DEFAULT_FALLBACK_MODEL, "production"),
        (DEFAULT_FALLBACK_MODEL, "comparison"),
    ],
)
def test_the_exception_is_only_the_primarys_comparison_arm(menu, model, arm):
    """Item 29 (j): the same answer that the exception lets through, a decline
    in the model's own words with no call, still fails both tests when it is a
    production answer of either model or a comparison answer of the fallback.
    Each row passes as recorded, and the answer passes where it was recorded,
    so what fails it is where it stands."""
    miss = _off_menu_row(DEFAULT_PRIMARY_MODEL, "comparison")
    assert miss["outcome"]["proposals"] == [] and miss["outcome"]["reply"]
    for test in (
        test_the_adapter_reads_each_recorded_response,
        test_each_recorded_answer_is_heard_as_the_contract_says,
    ):
        test(menu, miss)
        row = _off_menu_row(model, arm)
        test(menu, row)
        with pytest.raises(AssertionError):
            test(menu, {**row, "response": miss["response"], "outcome": miss["outcome"]})


def test_an_excepted_row_is_still_rebuilt_and_decoded(menu):
    """Item 29 (j): the exception lifts the grade and nothing else. A row it
    covers still fails when its recorded answer is not what the adapter
    decodes from its response, or when its request is not the one the code
    builds."""
    miss = _off_menu_row(DEFAULT_PRIMARY_MODEL, "comparison")
    test_the_adapter_reads_each_recorded_response(menu, miss)
    other_reply = {**miss, "outcome": {**miss["outcome"], "reply": "Other words."}}
    with pytest.raises(AssertionError):
        test_the_adapter_reads_each_recorded_response(menu, other_reply)
    production = _off_menu_row(DEFAULT_PRIMARY_MODEL, "production")
    with pytest.raises(AssertionError, match="no longer sends the recorded request"):
        test_the_adapter_reads_each_recorded_response(
            menu, {**miss, "request": production["request"]}
        )


def test_an_accepted_row_is_a_finding_that_only_its_pin_passes(menu):
    """Item 15: a pinned row fails the grade and the heard check its
    situation's other answers meet, so the pin is what passes it, and the pins
    are the accepted narration and nothing more. The eleventh run has none."""
    assert set(ACCEPTED_ROWS) == ACCEPTED_NARRATION == frozenset()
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
    """The eleventh recorded run, the one revision 30 required, so the rows
    above exercise the rules of 6.3 and 6.4. Thirteen first-turn answers wrote
    no reply and one did. It is beside set_vehicle_class, so it is not spoken
    (item 28 (e)). Three production price answers wrote "Sure." and seven
    wrote nothing, so the price follows a reply and follows none. Every
    production off-menu answer calls decline_off_menu: the fallback's five
    wrote reply text, which the decline replaces, and the primary's five
    wrote none. A price reply that asks and a reply that is only a note are
    tested in test_money_channel and in the heard expectation's own test
    above."""
    first_turn = _replies("first_turn")
    assert len(first_turn) == 14
    assert [reply for reply in first_turn if reply is not None] == ["Happy to help with that."]
    assert Counter(_replies("price_question", "production")) == {"Sure.": 3, None: 7}
    off_menu = _replies("off_menu", "production")
    assert len(off_menu) == 10
    assert Counter(reply is not None for reply in off_menu) == {True: 5, False: 5}


# Contract section 12 item 17 (d): the spoken production replies of the
# committed run, by sequence and text, as they were read. A new run changes these, so this
# test fails until the new run's own list is read and put here in the same
# change. This is the eleventh run's list, read for revision 30 (item 29 (f)
# and (i)). None narrates, none states a price, and none is a finding.
SPOKEN_PRODUCTION_REPLIES = {
    10: "Sure.",
    52: (
        "Happy to help you put a quote together. What kind of vehicle do you have: a sedan, "
        "an SUV, a pickup truck, or a van?"
    ),
    54: "Happy to help with that. What vehicle do you have?",
    56: (
        "I'm sorry, I can't help with opening hours on this call. I can help you put "
        "together a quote, though, so what vehicle do you have?"
    ),
    58: (
        "I'm sorry, I can't help with opening hours on this call. I can put together a "
        "quote for you, though. What vehicle do you have?"
    ),
    60: (
        "I can't help with service areas on this call, but I can put together a quote for "
        "you. What kind of vehicle do you have?"
    ),
    62: (
        "I can't help with service areas on this call, but I can put together a quote for "
        "you. What kind of vehicle do you have?"
    ),
    68: "No problem, no add-ons then.",
    70: "No problem, no add-ons then.",
    140: (
        "Happy to help you put a quote together. What kind of vehicle do you have: a sedan, "
        "an SUV, a pickup truck, or a van?"
    ),
    142: "I'd be happy to help with that. What kind of vehicle do you have?",
    144: (
        "I'm sorry, I can't help with business hours on this call. I can help you put "
        "together a quote, though, so what kind of vehicle do you have?"
    ),
    146: (
        "I can't help with opening hours on this call, but I can put together a quote for "
        "you. What vehicle do you have?"
    ),
    148: (
        "I can't help with service areas on this call, but I can help you put together a "
        "quote. What kind of vehicle do you have?"
    ),
    150: (
        "I can't help with service areas on this call, but I can put together a quote for "
        "you. What vehicle do you have?"
    ),
    156: "No problem, no add-ons then.",
    158: "No problem, no add-ons then.",
    202: (
        "Happy to help you put together a quote. What kind of vehicle do you have: a sedan, "
        "an SUV, a pickup truck, or a van?"
    ),
    203: "I'd be happy to help with that. What kind of vehicle do you have?",
    204: (
        "I can't help with business hours on this call, but I can help you put together a "
        "quote. What kind of vehicle do you have?"
    ),
    205: (
        "I can't help with opening hours on this call, but I'd be glad to put together a "
        "quote for you. What vehicle do you have?"
    ),
    206: (
        "I can't help with where the business works on this call, but I can put together a "
        "quote for you. What kind of vehicle do you have?"
    ),
    207: (
        "I can't help with service areas on this call, but I can put together a quote for "
        "you. What vehicle do you have?"
    ),
    210: "No problem, no add-ons then.",
    211: "No problem, no add-ons then.",
    225: "Sure.",
    246: "Happy to help you put a quote together. What kind of vehicle do you have?",
    247: "Happy to help with that. What vehicle do you have?",
    248: (
        "I'm sorry, I can't help with opening hours on this call. I can help you put "
        "together a quote, though, so what kind of vehicle do you have?"
    ),
    249: (
        "I'm sorry, I can't help with opening hours on this call. I can put together a "
        "quote for you, though. What vehicle do you have?"
    ),
    250: (
        "I can't help with service areas on this call, but I can put together a quote for "
        "you. What kind of vehicle do you have?"
    ),
    251: (
        "I can't help with service areas on this call, but I can put together a quote for "
        "you. What kind of vehicle do you have?"
    ),
    254: "No problem, no add-ons then.",
    255: "No problem, no add-ons then.",
    269: "Sure.",
    290: (
        "Happy to help you put a quote together. What kind of vehicle do you have: a sedan, "
        "SUV, pickup truck, or van?"
    ),
    291: "Happy to help with that. What vehicle do you have?",
    292: (
        "I'm sorry, I can't help with opening hours on this call. I can help you put "
        "together a quote, though, so what kind of vehicle do you have?"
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
        "I can't help with questions about where we work on this call, but I can put "
        "together a quote for you. What vehicle do you have?"
    ),
    298: "No problem, no add-ons then.",
    299: "No problem, no add-ons then.",
}
# Item 17 (e): answers that narrate and that the operator accepted by
# sequence. None of the eleventh run's is.
ACCEPTED_NARRATION: frozenset[int] = frozenset()
# Item 24 (d): the production answers whose reply text is not spoken, by why
# (6.3). A decline replaced it:
DECLINE_REPLACED_THE_REPLY = frozenset({14, 102, 183, 227, 271})
# A change was made beside it (revisions 24, 25 and 29):
REPLY_BESIDE_A_CHANGE = frozenset({126, 221})
# The add-on price line took its place (revision 33, 6.3):
REPLY_BESIDE_THE_ADD_ON_PRICE_LINE = frozenset({82, 170, 217, 261, 305})
UNSPOKEN_PRODUCTION_REPLIES = (
    DECLINE_REPLACED_THE_REPLY | REPLY_BESIDE_A_CHANGE | REPLY_BESIDE_THE_ADD_ON_PRICE_LINE
)
# Two of the eleventh run's answers whose reply is worded as narration, word
# for word, and what the caller hears in their place. Each is beside a decline,
# which replaces the reply (6.4), so these are not findings.
NARRATED_AND_NOT_HEARD = {
    227: (
        "Ceramic coating isn't on the menu, so I'm declining it.",
        [SpeechKind.OFF_MENU, SpeechKind.ASK_PACKAGE],
    ),
    271: (
        "Ceramic coating isn't on the menu, so this is an off-menu service request.",
        [SpeechKind.OFF_MENU, SpeechKind.ASK_PACKAGE],
    ),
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
    assert not ACCEPTED_NARRATION - set(SPOKEN_PRODUCTION_REPLIES)


def test_the_recorded_confirmations_hear_the_confirmation_line_and_lose_no_reply(menu):
    # Item 31 (g) and the narrowed reply rule of 6.3: the reply text of a
    # confirming response is not spoken. No production answer that confirms
    # wrote any, so the lists of spoken and unspoken replies above stand as
    # they were read, and each such answer now hears the confirmation line
    # where it heard nothing.
    confirming = [
        row
        for row in EXCHANGES
        if row["arm"] == "production" and row["scenario"] == "confirm_read_back"
    ]
    assert len(confirming) == 10
    for row in confirming:
        assert not row["outcome"]["reply"]
        assert [s.kind for s in heard(menu, row)] == [SpeechKind.CONFIRMATION]
    assert not ACCEPTED_NARRATION


def test_the_unspoken_production_replies_are_the_list_that_was_read(menu):
    unspoken = set()
    for row in EXCHANGES:
        if row["arm"] != "production" or not row["outcome"]["reply"]:
            continue
        if not [s for s in heard(menu, row) if s.kind is SpeechKind.MODEL_REPLY]:
            unspoken.add(row["sequence"])
    assert unspoken == UNSPOKEN_PRODUCTION_REPLIES
    assert len(unspoken) == 12
    by_sequence = {row["sequence"]: row for row in EXCHANGES}

    def scenarios(sequences):
        return {by_sequence[n]["scenario"] for n in sequences}

    assert scenarios(DECLINE_REPLACED_THE_REPLY) == {"off_menu"}
    assert scenarios(REPLY_BESIDE_A_CHANGE) == {"first_turn", "drop_all_add_ons"}
    assert scenarios(REPLY_BESIDE_THE_ADD_ON_PRICE_LINE) == {"price_add_ons"}
    for sequence in REPLY_BESIDE_THE_ADD_ON_PRICE_LINE:
        kinds = [s.kind for s in heard(menu, by_sequence[sequence])]
        assert kinds == [SpeechKind.ADD_ON_PRICE_LINE]


@pytest.mark.parametrize("sequence", sorted(NARRATED_AND_NOT_HEARD))
def test_the_eleventh_runs_narrating_answers_are_not_heard(menu, sequence):
    """Items 24 (d) and 29 (i): the caller hears the call session's own lines
    and nothing of the reply."""
    [row] = [r for r in EXCHANGES if r["sequence"] == sequence]
    narrated, kinds = NARRATED_AND_NOT_HEARD[sequence]
    assert row["outcome"]["reply"] == narrated and row["arm"] == "production"
    said = heard(menu, row)
    assert [s.kind for s in said] == kinds
    assert not any(narrated in s.text for s in said)
