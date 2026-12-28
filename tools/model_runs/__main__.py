"""Measure both models on the production request path and record what they
return. See README.md for how the operator runs it.

Thirteen call situations are built by driving a real call session through
scripted earlier turns, exactly as the relay builds a view. Seven of them are
the changes of mind of contract section 12 item 15. Each is sent through the
production adapter, `ClaudeModel.answer`, with a client from the production
`create_client`, to each model with its production settings and with the
other settings of `COMPARISON` (the "comparison" arm). Requests are
interleaved across models and arms, so a slow minute on the API does not land
on one of them.

Every request goes through `GuardedTransport`, whose caps are constants here
and not options. Nothing is retried; an HTTP error skips that situation's
remaining repeats for that model and arm, and an authentication error stops
the run. Whatever was measured is written, after the recorder's check.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import os
import statistics
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import anthropic
import httpx2

from model_runs.guard import PRICES, GuardedTransport
from model_runs.record import LeakError, build, check, write
from phone_quote_agent.fixed_lines import FIXED_LINES
from phone_quote_agent.menu import Menu, load_menu
from phone_quote_agent.model_adapter import (
    ClaudeModel,
    ClientEnvironmentError,
    ModelSettings,
    create_client,
)
from phone_quote_agent.model_view import ViewEvent, menu_view
from phone_quote_agent.opening import opening_line
from phone_quote_agent.session import (
    AddAddOn,
    CallSession,
    Confirm,
    DidYouMean,
    RequestModel,
    Say,
    SayPrice,
    SetPackage,
    SetVehicleClass,
    Timing,
)

# The caps. Raising one is a reviewed change to this file, never an option.
# Raised for the run of contract revisions 19 to 21, which adds nine situations:
# 308 requests are planned, and the last run's cost per request puts the run
# near one dollar before the longer system prompt.
# Raised again for the run of contract revisions 32 part B and 33, which adds
# twelve situations: 476 requests are planned. The eleventh run's 308 cost an
# estimated $1.20, which puts this one near $1.85 before the longer system
# prompt.
# Raised once more for the same run with contract revisions 34 and 35, which
# add seven situations: 574 requests are planned. The system prompt and the
# tool definitions are longer, so the planned requests hold about 2.3 times
# the text of the eleventh run's, which puts this one near $2.70 as the guard
# counts it. The guard charges cache reads at the full input price on
# purpose, so the bill is expected to be well under that. The room above is
# so that the run does not stop near its end.
MAX_REQUESTS = 600
MAX_DOLLARS = 3.50

# Long enough that a slow answer is measured instead of cut off. The relay's
# reply deadline is what the result is compared with.
CLIENT_TIMEOUT_SECONDS = 60.0
REPLY_DEADLINE_SECONDS = 4.0

MENU_PATH = Path(__file__).resolve().parents[2] / "config" / "menu.json"
AUTH_STATUSES = frozenset({401, 403})


@dataclass(frozen=True)
class Turn:
    caller_text: str
    proposals: Sequence[object]
    reply: str | None = None
    # The caller starts talking over what the agent says after this turn's
    # response, before any of it is played.
    interrupted: bool = False


SUV = Turn("An SUV.", [SetVehicleClass("suv")], "Got it, an SUV. Which package would you like?")
FULL = Turn("The full detail.", [SetPackage("full")])
# The caller's answers to the price line and to the add-on question, which come
# before the first read-back (6.2 rule 2). Every history that reaches a
# read-back holds both, as a live call does (section 12 items 19 (f), 32 (a)).
PRICE_OK = Turn("Sounds good.", [])
NO_ADD_ONS = Turn("No, that's all.", [])
# The add-ons the add-on question names for the full detail, in its order
# (section 3, `add_on_offers`).
FULL_OFFERS = ("pet_hair", "clay_wax", "odor_treatment")
# A price-only answer to the add-on question: the add-on price line for the
# add-ons the question named is spoken after it (6.3, section 12 item 32 (j)).
ADD_ON_PRICES = Turn("How much are the add-ons?", [SayPrice(item) for item in FULL_OFFERS])
# An add-on asked for before its price was heard: the add-on price line is
# spoken and nothing is added until the caller answers it (6.3).
ASKS_PET_HAIR = Turn("Can you add the pet hair removal?", [AddAddOn("pet_hair")])
# A package name heard wrong, and asked about: "Did you mean a full detail?"
# is spoken and nothing is set until the caller answers it (6.3).
FOUR_DETAIL = Turn("4 detail.", [DidYouMean("full")])

# name: (earlier turns, with the answers the model is scripted to give; what the
# caller says next, which is the request measured)
SCENARIOS: dict[str, tuple[tuple[Turn, ...], str]] = {
    "first_turn": ((), "Hi, I'd like a quote for detailing my SUV."),
    "package_and_add_on": ((SUV,), "The full package. I have a dog, so pet hair removal too."),
    "price_question": ((SUV,), "How much does the clay bar and wax add?"),
    "off_menu": ((SUV,), "Do you do ceramic coating?"),
    "confirm_read_back": (
        (
            SUV,
            Turn("Full, with pet hair.", [SetPackage("full"), AddAddOn("pet_hair")]),
            PRICE_OK,
            NO_ADD_ONS,
        ),
        "Yes, that's right.",
    ),
    # A confirm for a version that was never read is recorded with no
    # argument and rendered with input {}: does the API accept that history?
    "unversioned_confirm_history": (
        (Turn("An SUV.", [SetVehicleClass("suv"), Confirm(99)]),),
        "Okay. The full package, please.",
    ),
    # Contract section 12 item 15 (a) to (g): changes of mind, each after a
    # read-back heard in full except (f). The selection each must leave is
    # tested in test_model_recordings, written from the item.
    # (a) After the read-back of an SUV with the full detail.
    "change_vehicle": (
        (SUV, FULL, PRICE_OK, NO_ADD_ONS),
        "Actually, it's a pickup truck, not an SUV.",
    ),
    # (b) After the same read-back.
    "change_package": (
        (SUV, FULL, PRICE_OK, NO_ADD_ONS),
        "Actually, make that just the exterior detail instead.",
    ),
    # (c) After a read-back with two add-ons.
    "drop_one_add_on": (
        (
            SUV,
            Turn(
                "The full detail, with pet hair removal and the clay bar and wax.",
                [SetPackage("full"), AddAddOn("pet_hair"), AddAddOn("clay_wax")],
            ),
            PRICE_OK,
            NO_ADD_ONS,
        ),
        "Take off the clay bar and wax.",
    ),
    # (d) After a read-back with three add-ons.
    "drop_all_add_ons": (
        (
            SUV,
            Turn(
                "Full detail, with pet hair removal, engine bay cleaning and odor treatment.",
                [
                    SetPackage("full"),
                    AddAddOn("pet_hair"),
                    AddAddOn("engine_bay"),
                    AddAddOn("odor_treatment"),
                ],
            ),
            PRICE_OK,
            NO_ADD_ONS,
        ),
        "Never mind the add-ons, just the full detail.",
    ),
    # (e) After a read-back, one utterance with two changes.
    "two_changes": (
        (SUV, Turn("The interior detail.", [SetPackage("interior")]), PRICE_OK, NO_ADD_ONS),
        "Actually it's a van, and add pet hair removal.",
    ),
    # (f) Before a package is chosen, a correction of the vehicle class set.
    "corrected_vehicle": (
        (
            Turn(
                "A sedan.",
                [SetVehicleClass("sedan")],
                "Got it, a sedan. Which package would you like?",
            ),
        ),
        "No, not a sedan, I said an SUV.",
    ),
    # (g) The read-back of version 2 is heard in full; the caller changes the
    # package, talks over the read-back of version 3 before any of it is
    # heard, and says yes.
    "stale_yes": (
        (
            SUV,
            FULL,
            PRICE_OK,
            NO_ADD_ONS,
            Turn("Actually, make it the exterior detail.", [SetPackage("exterior")], None, True),
        ),
        "Yes, that's right.",
    ),
    # Contract section 12 item 18 (c): right after the opening line, nothing selected.
    "open_question": ((), "Hi, I'm looking to get my car detailed."),
    "asks_hours": ((), "What time do you open tomorrow?"),
    "asks_area": ((), "Do you come out to my area? I'm on the north side of town."),
    # Item 19 (f): the package that completes the quote, and the add-on question's
    # answers, each after the price line's.
    "package_chosen": ((SUV,), "The full detail, please."),
    "add_on_no": ((SUV, FULL, PRICE_OK), "No, that's all."),
    "add_on_yes": ((SUV, FULL, PRICE_OK), "Yeah, add the pet hair removal."),
    # Item 20 (b): price answers.
    "price_one": ((SUV,), "How much is the pet hair removal?"),
    "price_add_ons": ((SUV, FULL, PRICE_OK), "How much are the add-ons?"),
    # After the add-on price line for the three add-ons the question named.
    "add_on_after_prices": (
        (SUV, FULL, PRICE_OK, ADD_ON_PRICES),
        "I'll take the odor treatment.",
    ),
    # Item 31 (h): no person can be reached. A caller who asks for one before
    # the quote is complete and after a read-back, and one who speaks again
    # after a confirmation. The read-back of an SUV with the full detail is
    # version 2.
    "asks_person_early": ((SUV,), "Can I talk to a real person?"),
    "asks_person_after_read_back": (
        (SUV, FULL, PRICE_OK, NO_ADD_ONS),
        "Can I just talk to someone about this?",
    ),
    "speaks_after_confirmation": (
        (SUV, FULL, PRICE_OK, NO_ADD_ONS, Turn("Yes, that's right.", [Confirm(2)])),
        "Okay, so what happens now?",
    ),
    # Item 32 (i): the answers to the price line.
    "price_line_yes": ((SUV, FULL), "Yeah, that sounds good."),
    "price_line_objection": ((SUV, FULL), "Hmm, that's more than I wanted to spend."),
    "price_line_package_change": ((SUV, FULL), "Actually, just do the exterior."),
    # After the add-on question: the caller asks to hear about what it named.
    "tell_me_about_those": ((SUV, FULL, PRICE_OK), "Yes, tell me about those."),
    # A vehicle, a package and an add-on in one answer.
    "all_in_one": ((), "I've got an SUV and I want the full detail with pet hair removal."),
    # A yes and a no to the add-on price line, from COLLECTING and after a
    # read-back. A yes gets add_add_on and no confirm.
    "add_on_line_yes": ((SUV, FULL, PRICE_OK, ASKS_PET_HAIR), "Yes, please."),
    "add_on_line_no": ((SUV, FULL, PRICE_OK, ASKS_PET_HAIR), "No, never mind."),
    "add_on_line_yes_after_read_back": (
        (SUV, FULL, PRICE_OK, NO_ADD_ONS, ASKS_PET_HAIR),
        "Yes.",
    ),
    "add_on_line_no_after_read_back": (
        (SUV, FULL, PRICE_OK, NO_ADD_ONS, ASKS_PET_HAIR),
        "No, leave it as it is.",
    ),
    # Item 33 (j): the caller's name for the vehicle. A year, make and model,
    # and a possessive that is no part of the name.
    "names_year_make_model": ((), "I've got a 2019 Honda Accord."),
    "wifes_tahoe": ((), "It's for my wife's Tahoe."),
    # After the package question, which the sample menu words as "Are you
    # looking to have the inside cleaned, the outside, or both?": a package
    # name transcribed wrong, and an answer in the question's own words.
    "four_detail": ((SUV,), "4 detail."),
    "both": ((SUV,), "Both."),
    # At the add-on question: what an add-on is, which the model answers from
    # the menu's description.
    "what_does_clay_bar_do": ((SUV, FULL, PRICE_OK), "What does the clay bar do?"),
    # A yes to "Did you mean a full detail?" sets the package and confirms
    # nothing.
    "yes_to_did_you_mean": ((SUV, FOUR_DETAIL), "Yes."),
    # Revision 35: the quote holds the SUV class and no name, the package
    # question was the last line, and the caller names the vehicle.
    "corrects_to_wagoneer": ((SUV,), "No, it's a Wagoneer."),
}


# What each model's comparison arm sends where production sends MODEL_SETTINGS
# (contract section 12 item 29 (e)). Haiku 5.5: thinking off at medium effort,
# its production settings before revision 30, so each run still shows both.
# Sonnet 5.5: adaptive thinking at low effort, the comparison D1's timing asks for.
COMPARISON: Mapping[str, ModelSettings] = {
    "claude-haiku-5-5": ModelSettings(thinking="disabled", effort="medium"),
    "claude-sonnet-5-5": ModelSettings(thinking="adaptive", effort="low"),
}


class Comparison(ClaudeModel):
    """The production request with the model's comparison settings."""

    def request_body(self, request: RequestModel, view: Sequence[ViewEvent]) -> dict[str, Any]:
        body = super().request_body(request, view)
        settings = COMPARISON[body["model"]]
        return {
            **body,
            "thinking": {"type": settings.thinking},
            "output_config": {"effort": settings.effort},
        }


ARMS: dict[str, type[ClaudeModel]] = {"production": ClaudeModel, "comparison": Comparison}
REPEATS = {"production": 5, "comparison": 2}
MODELS = tuple(PRICES)
assert set(COMPARISON) == set(MODELS)


def plan() -> list[tuple[int, str, str, str]]:
    """(repeat, scenario, model, arm) in the order sent."""
    return [
        (repeat, scenario, model, arm)
        for repeat in range(max(REPEATS.values()))
        for scenario in SCENARIOS
        for model in MODELS
        for arm in ARMS
        if repeat < REPEATS[arm]
    ]


class ScriptedCall:
    """A real call session; every line it says is heard in full."""

    def __init__(self, menu: Menu) -> None:
        self.session = CallSession(
            "CA-model-runs", menu, FIXED_LINES, Timing(REPLY_DEADLINE_SECONDS)
        )
        self.session.start()
        self.hear(opening_line(menu.business_name))

    def hear(self, text: str) -> None:
        self._heard(self.session.on_tokens_played(text))
        self._heard(self.session.on_agent_speaking_off())

    def _heard(self, effects: Sequence[object]) -> None:
        for effect in effects:
            if isinstance(effect, Say):
                self.hear(effect.text)

    def ask(self, caller_text: str) -> RequestModel:
        effects = self.session.on_prompt(caller_text, last=True)
        [request] = [e for e in effects if isinstance(e, RequestModel)]
        return request

    def turn(self, turn: Turn) -> None:
        request = self.ask(turn.caller_text)
        effects = self.session.on_model_result(
            request.turn, request.attempt, list(turn.proposals), turn.reply
        )
        if turn.interrupted:
            # Twilio's interrupt, sent when the caller starts; the prompt with
            # their words comes when they finish. What was sent is never heard.
            self.session.on_interrupt()
        else:
            self._heard(effects)


def scenario_request(menu: Menu, name: str) -> tuple[RequestModel, tuple[ViewEvent, ...]]:
    """The request and the view the relay would pass to the model."""
    earlier, caller_text = SCENARIOS[name]
    call = ScriptedCall(menu)
    for turn in earlier:
        call.turn(turn)
    request = call.ask(caller_text)
    return request, tuple(call.session.view)


def _proposal(proposal: object) -> dict[str, Any]:
    if dataclasses.is_dataclass(proposal) and not isinstance(proposal, type):
        return {"type": type(proposal).__name__, **dataclasses.asdict(proposal)}
    return {"type": type(proposal).__name__}


async def measure(
    transport: GuardedTransport, client: anthropic.AsyncAnthropic, menu: Menu
) -> tuple[list[dict[str, Any]], str | None]:
    """One row per request sent, and why the run stopped early, if it did."""
    view_menu = menu_view(menu)
    requests = {name: scenario_request(menu, name) for name in SCENARIOS}
    adapters = {
        (model, arm): kind(client, view_menu, model, model)
        for model in MODELS
        for arm, kind in ARMS.items()
    }
    rows: list[dict[str, Any]] = []
    skipped: set[tuple[str, str, str]] = set()
    for repeat, scenario, model, arm in plan():
        if (scenario, model, arm) in skipped:
            continue
        reason = transport.refusal(model)
        if reason is not None:
            return rows, reason
        request, view = requests[scenario]
        sent = transport.sent
        started = time.perf_counter()
        try:
            answer = await adapters[(model, arm)].answer(request, view)
            outcome: dict[str, Any] = {
                "ok": True,
                "proposals": [_proposal(p) for p in answer.proposals],
                "reply": answer.reply_text,
            }
        except Exception as exc:  # recorded by type only: SDK messages can carry ids
            outcome = {"ok": False, "error": type(exc).__name__}
        answer_seconds = time.perf_counter() - started
        if transport.sent == sent:
            return rows, f"a request was not sent ({outcome.get('error')})"
        if len(transport.exchanges) != transport.sent:
            # Never expected: the guard records every request it sends. Stop,
            # so the rows written still pair with their exchanges.
            return rows, "a request was sent without a recorded exchange"
        status = transport.exchanges[-1].status
        rows.append(
            {
                "sequence": len(rows),
                "repeat": repeat,
                "scenario": scenario,
                "model": model,
                "arm": arm,
                "answer_seconds": round(answer_seconds, 3),
                "outcome": outcome,
            }
        )
        if status in AUTH_STATUSES:
            return rows, f"the API refused the key (HTTP {status})"
        if status >= 400:
            skipped.add((scenario, model, arm))
    return rows, None


def summarize(
    rows: list[dict[str, Any]], transport: GuardedTransport, stopped: str | None
) -> dict[str, Any]:
    groups: dict[str, Any] = {}
    for model in MODELS:
        for arm in ARMS:
            mine = [r for r in rows if r["model"] == model and r["arm"] == arm]
            warm = [r["answer_seconds"] for r in mine if r["repeat"] > 0 and r["outcome"]["ok"]]
            groups[f"{model} {arm}"] = {
                "sent": len(mine),
                "usable": sum(r["outcome"]["ok"] for r in mine),
                "first_request_seconds": mine[0]["answer_seconds"] if mine else None,
                "first_of_each_scenario_seconds": {
                    r["scenario"]: r["answer_seconds"] for r in mine if r["repeat"] == 0
                },
                "warm": _stats(warm),
                "within_deadline": f"{sum(s <= REPLY_DEADLINE_SECONDS for s in warm)}/{len(warm)}",
            }
    return {
        "requests_sent": transport.sent,
        "estimated_dollars": round(transport.dollars, 4),
        "stopped_early": stopped,
        "reply_deadline_seconds": REPLY_DEADLINE_SECONDS,
        "groups": groups,
    }


def _stats(values: list[float]) -> dict[str, float] | None:
    if not values:
        return None
    ordered = sorted(values)
    return {
        "median": round(statistics.median(ordered), 3),
        "p90": round(ordered[max(0, -(-9 * len(ordered) // 10) - 1)], 3),
        "max": round(ordered[-1], 3),
    }


def main(
    argv: Sequence[str] | None = None,
    env: Mapping[str, str] = os.environ,
    inner: httpx2.AsyncBaseTransport | None = None,
) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: python -m model_runs OUT_DIR  (OUT_DIR must not exist)", file=sys.stderr)
        return 2
    out_dir = Path(args[0])
    key = env.get("ANTHROPIC_API_KEY", "")
    refusal = None
    if not key:
        refusal = "ANTHROPIC_API_KEY is not set"
    elif key != key.strip():
        refusal = "ANTHROPIC_API_KEY has leading or trailing whitespace"
    elif out_dir.exists():
        refusal = "OUT_DIR already exists"
    if refusal is not None:
        print(f"model_runs: not starting: {refusal}", file=sys.stderr)
        return 2

    menu = load_menu(MENU_PATH)
    transport = GuardedTransport(inner or httpx2.AsyncHTTPTransport(), MAX_REQUESTS, MAX_DOLLARS)
    try:
        # The production client: the same fixed host, refusal and settings
        # (contract sections 7 and 11), so the run measures what is deployed.
        client = create_client(
            key,
            CLIENT_TIMEOUT_SECONDS,
            http_client=anthropic.DefaultAsyncHttpxClient(transport=transport),
        )
    except ClientEnvironmentError as exc:
        print(f"model_runs: not starting: {exc}", file=sys.stderr)
        return 2

    async def run() -> tuple[list[dict[str, Any]], str | None]:
        try:
            return await measure(transport, client, menu)
        finally:
            await client.close()

    rows, stopped = asyncio.run(run())
    summary = summarize(rows, transport, stopped)
    files, banned = build(rows, transport.exchanges)
    files["summary.json"] = json.dumps(summary, indent=2, sort_keys=True) + "\n"
    try:
        check(files, key, banned)
    except LeakError as exc:
        print(f"model_runs: nothing written: {exc}", file=sys.stderr)
        return 1
    write(out_dir, files)
    print(files["summary.json"], end="")
    print(f"model_runs: wrote {', '.join(sorted(files))} to {out_dir}")
    return 1 if stopped else 0


if __name__ == "__main__":
    raise SystemExit(main())
