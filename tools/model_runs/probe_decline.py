"""A probe of the finding of the tenth recorded model run: at `off_menu` the
primary model declined in its own words in three of five production answers
and did not call decline_off_menu (sequences 182, 226 and 270).

Four forms of one request, twenty answers each, the forms taking turns:

- `control`: the request the tenth run sent for that situation, byte for
  byte.
- `thinking_low`: the control with two settings changed together, thinking
  from disabled to adaptive and effort from medium to low. They are the run
  tool's comparison arm. A pass is credited to the pair, not to either one.
- `prompt`: the control with one sentence added to the system prompt's
  off-menu paragraph.
- `tool`: the control with that sentence added to decline_off_menu's
  description instead.

How the answers are read, fixed here before any answer exists: an answer
passes when its only tool call is decline_off_menu. A form is a candidate only
when all twenty of its answers pass; nineteen is not a pass. If the control
also passes all twenty, the probe has not reproduced the finding and settles
nothing, whatever the other forms did.

A probe that stopped for any reason is not read. The finding counts as
reproduced only when at least one usable control answer is not a decline: an
answer that was lost or unusable is not evidence either way.

The baseline is the body RUN10_DIR's requests.jsonl holds under the control's
digest. That file is written with sorted keys, which is not the order the
request went out in, so each key set is put back in the order the code's own
request has it. Before anything is sent, the bytes the production client would
send for the control and for `thinking_low` are taken from that client, with
no network behind it, and the probe refuses to start unless their sha256 are
the two the tenth run recorded, fixed below. Nothing here changes the call:
the forms exist only in this tool, and their answers are evidence for the
next contract revision, not recordings the replay tests read.

    python -m model_runs.probe_decline OUT_DIR RUN10_DIR

OUT_DIR must not exist. The key is read from ANTHROPIC_API_KEY, as the run
tool reads it.
"""

from __future__ import annotations

import asyncio
import copy
import json
import os
import statistics
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import anthropic
import httpx2

from model_runs.__main__ import CLIENT_TIMEOUT_SECONDS, MENU_PATH, scenario_request
from model_runs.guard import GuardedTransport
from model_runs.probe import SCENARIO, Body, Fixed, _system, _tool, declines, execute, plan
from model_runs.record import request_hash
from phone_quote_agent.menu import load_menu
from phone_quote_agent.model_adapter import DEFAULT_PRIMARY_MODEL, ClaudeModel, create_client
from phone_quote_agent.model_view import menu_view

REPEATS = 20
MAX_REQUESTS = 80
MAX_DOLLARS = 0.25
CONTROL = "control"
PAIR = "thinking_low"
# sha256 of the request bytes the tenth run sent at off_menu to the primary
# model: its production arm, and its comparison arm (adaptive thinking at low
# effort). They are the names those requests have in that run's files.
RUN10_SENT_SHA256 = {
    CONTROL: "af728d5207c99ecc3713cec274543f3f256a38b87da2181a6953cc8eaac3857d",
    PAIR: "5ed3e27f9b2b955c0b2baff316246767ed05764f1330e04f6ef7f1d7f8c3a3a2",
}
# A key the client never reads: the preflight sends nothing.
NO_KEY = "preflight-sends-nothing"
# The off-menu sentence of the system prompt, and the sentence two forms add.
OFF_MENU_RULE = (
    "If they ask for something the menu does not cover, such as another kind of vehicle or "
    "service, or a discount, call decline_off_menu."
)
IN_PROMPT = (
    " Do not decline it in your own words: once you call decline_off_menu, the decline is "
    "said for you, in your voice."
)
IN_TOOL = (
    " Do not decline in your own words: once you call this tool, the decline is said for "
    "you, in your voice."
)
THINKING_OFF: Body = {"thinking": {"type": "disabled"}, "output_config": {"effort": "medium"}}
THINKING_LOW: Body = {"thinking": {"type": "adaptive"}, "output_config": {"effort": "low"}}


def _thinking_low(body: Body) -> Body:
    """The body with both settings of the comparison arm. The baseline must
    hold the production pair, so the form changes exactly these two."""
    if {key: body.get(key) for key in THINKING_OFF} != THINKING_OFF:
        raise ValueError("the baseline does not have thinking disabled at medium effort")
    return {**copy.deepcopy(body), **copy.deepcopy(THINKING_LOW)}


def _described(body: Body, name: str, added: str) -> Body:
    [tool] = [t for t in body["tools"] if t["name"] == name]
    if added in tool["description"]:
        raise ValueError(f"already in the description of {name}: {added!r}")
    return _tool(body, name, tool["description"] + added)


FORMS: dict[str, Callable[[Body], Body]] = {
    CONTROL: copy.deepcopy,
    PAIR: _thinking_low,
    "prompt": lambda b: _system(b, OFF_MENU_RULE, OFF_MENU_RULE + IN_PROMPT),
    "tool": lambda b: _described(b, "decline_off_menu", IN_TOOL),
}


def probe_plan() -> list[tuple[int, str]]:
    """(repeat, form) in the order sent: the forms take turns."""
    return plan(list(FORMS), REPEATS)


Orders = dict[frozenset[str], tuple[str, ...]]


def key_orders(value: Any, found: Orders | None = None) -> Orders:
    """The order of the keys of every object in `value` that has more than
    one, by its set of keys. One set in two orders is refused."""
    found = {} if found is None else found
    if isinstance(value, dict):
        if len(value) > 1 and found.setdefault(frozenset(value), tuple(value)) != tuple(value):
            raise ValueError(f"two key orders for {sorted(value)}")
        for inner in value.values():
            key_orders(inner, found)
    elif isinstance(value, list):
        for inner in value:
            key_orders(inner, found)
    return found


def ordered(value: Any, orders: Orders) -> Any:
    """`value` with every object's keys in the order `orders` gives its key
    set. A key set with no order is refused, not guessed."""
    if isinstance(value, dict):
        keys = tuple(value)
        if len(value) > 1:
            if frozenset(value) not in orders:
                raise ValueError(f"no key order for {sorted(value)}")
            keys = orders[frozenset(value)]
        return {key: ordered(value[key], orders) for key in keys}
    if isinstance(value, list):
        return [ordered(inner, orders) for inner in value]
    return value


def code_body() -> Body:
    """The request the code builds for the probed situation: the source of
    the key orders, and of nothing else."""
    menu = load_menu(MENU_PATH)
    request, view = scenario_request(menu, SCENARIO)
    return ClaudeModel(create_client(NO_KEY, CLIENT_TIMEOUT_SECONDS), menu_view(menu)).request_body(
        request, view
    )


def baseline(run_dir: Path) -> Body:
    """The body the tenth run's requests.jsonl holds under the control's
    digest, with its keys back in the order the code sends them."""
    with (run_dir / "requests.jsonl").open(encoding="utf-8") as lines:
        found = [
            entry["body"]
            for entry in map(json.loads, lines)
            if entry["request"] == RUN10_SENT_SHA256[CONTROL]
        ]
    if len(found) != 1:
        raise ValueError("RUN10_DIR does not hold the tenth run's off-menu request")
    [body] = found
    body.pop("stream", None)  # the client sets it
    result: Body = ordered(body, key_orders(code_body()))
    return result


class _Capture(httpx2.AsyncBaseTransport):
    """Sends nothing: it keeps the bytes of the request it is handed and
    answers with an error of its own."""

    content = b""

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        self.content = await request.aread()
        refused = {"type": "error", "error": {"type": "invalid_request_error", "message": "-"}}
        return httpx2.Response(400, json=refused)


def sent_digest(body: Body) -> str:
    """sha256 of the bytes the production client would send for `body`, taken
    from that client with no network behind it."""
    capture = _Capture()
    menu = load_menu(MENU_PATH)
    request, view = scenario_request(menu, SCENARIO)

    async def build() -> None:
        client = create_client(
            NO_KEY,
            CLIENT_TIMEOUT_SECONDS,
            http_client=anthropic.DefaultAsyncHttpxClient(transport=capture),
        )
        adapter = Fixed(client, menu_view(menu))
        adapter.body = body
        try:
            await adapter.answer(request, view)
        except anthropic.BadRequestError:
            pass
        finally:
            await client.close()

    asyncio.run(build())
    if not capture.content:
        raise ValueError("the client built no request")
    return request_hash(capture.content)


def verified(built: dict[str, Body]) -> dict[str, Body]:
    """`built`, once the control and the pair are, byte for byte, the two
    requests the tenth run sent."""
    for name, digest in RUN10_SENT_SHA256.items():
        if sent_digest(built[name]) != digest:
            raise ValueError(f"{name} is not the request the tenth run sent")
    return built


def bodies(control: Body) -> dict[str, Body]:
    """Every body the probe sends, built and checked before anything is sent."""
    built = {name: change(control) for name, change in FORMS.items()}
    if built[CONTROL] != control:
        raise ValueError("the control is not the recorded request")
    for name, body in built.items():
        if body["model"] != DEFAULT_PRIMARY_MODEL:
            raise ValueError(f"{name} is not for the primary model")
        if name != CONTROL and body == control:
            raise ValueError(f"{name} is the same request as the control")
    return built


def summarize(
    rows: list[dict[str, Any]], transport: GuardedTransport, stopped: str | None
) -> dict[str, Any]:
    forms: dict[str, Any] = {}
    seconds: dict[str, list[float]] = {}
    for row in rows:
        mine = forms.setdefault(
            row["arm"], {"sent": 0, "usable": 0, "declined": 0, "no_call": 0, "other_calls": 0}
        )
        mine["sent"] += 1
        mine["usable"] += row["outcome"]["ok"]
        seconds.setdefault(row["arm"], []).append(row["answer_seconds"])
        if not row["outcome"]["ok"]:
            continue
        if declines(row):
            mine["declined"] += 1
        elif not row["outcome"]["proposals"]:
            mine["no_call"] += 1
        else:
            mine["other_calls"] += 1
    for name, mine in forms.items():
        mine["median_answer_seconds"] = round(statistics.median(seconds[name]), 3)
    return {
        "requests_sent": transport.sent,
        "estimated_dollars": round(transport.dollars, 4),
        "stopped_early": stopped,
        "forms": forms,
        "reading": reading(forms, stopped),
    }


def reading(forms: Mapping[str, Mapping[str, Any]], stopped: str | None) -> dict[str, Any]:
    """The rule of this module's docstring, applied. Nothing is read from a
    probe that stopped, or that did not get every answer of every form."""

    def passed(name: str) -> bool:
        return forms[name]["declined"] == REPEATS

    whole = set(forms) == set(FORMS) and all(forms[name]["sent"] == REPEATS for name in FORMS)
    if stopped is not None or not whole:
        return {"complete": False, "finding_reproduced": None, "candidates": []}
    control = forms[CONTROL]
    # A usable control answer that is not a decline. A lost or unusable one
    # is not evidence that the finding is there.
    reproduced = control["no_call"] + control["other_calls"] > 0
    # Read only when the control failed, so the control is never among them.
    candidates = [name for name in FORMS if passed(name)] if reproduced else []
    return {"complete": True, "finding_reproduced": reproduced, "candidates": candidates}


def main(
    argv: Sequence[str] | None = None,
    env: Mapping[str, str] = os.environ,
    inner: httpx2.AsyncBaseTransport | None = None,
) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        print("usage: python -m model_runs.probe_decline OUT_DIR RUN10_DIR", file=sys.stderr)
        return 2
    return execute(
        "model_runs.probe_decline",
        Path(args[0]),
        env,
        inner,
        lambda: verified(bodies(baseline(Path(args[1])))),
        REPEATS,
        MAX_REQUESTS,
        MAX_DOLLARS,
        summarize,
    )


if __name__ == "__main__":
    raise SystemExit(main())
