"""A probe of one finding of the seventh recorded model run: at `off_menu`
the primary model stopped calling decline_off_menu once the input stopped
saying "the caller" (contract revision 23).

Each variant is the request the seventh run recorded for that situation with
one piece of wording changed, sent five times to the primary model. The
control replays the request the sixth run recorded for the same situation,
word for word. Both baselines are read from the runs' own files and never
built from the code, which has since changed: contract revision 24 put the
`apart` wording into the system prompt, and a probe built from today's
prompt would compare the fix with itself. A variant whose wording is already
in its baseline refuses to start.
Nothing here changes the call: the variants exist only in this tool, and
their answers are evidence for the next contract revision, not recordings
the replay tests read.

    python -m model_runs.probe OUT_DIR RUN7_DIR RUN6_DIR

OUT_DIR must not exist. RUN7_DIR and RUN6_DIR hold the seventh and the sixth
run's files. The key is read from ANTHROPIC_API_KEY, as the run tool reads
it.
"""

from __future__ import annotations

import asyncio
import copy
import json
import os
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import anthropic
import httpx2

from model_runs.__main__ import (
    AUTH_STATUSES,
    CLIENT_TIMEOUT_SECONDS,
    MENU_PATH,
    _proposal,
    scenario_request,
)
from model_runs.guard import GuardedTransport
from model_runs.record import LeakError, build, check, write
from phone_quote_agent.menu import load_menu
from phone_quote_agent.model_adapter import (
    DEFAULT_PRIMARY_MODEL,
    ClaudeModel,
    ClientEnvironmentError,
    create_client,
)
from phone_quote_agent.model_view import menu_view

SCENARIO = "off_menu"
REPEATS = 5
MAX_REQUESTS = 40
MAX_DOLLARS = 0.25

Body = dict[str, Any]


def _system(body: Body, old: str, new: str) -> Body:
    """The body with `old` replaced by `new` in the system prompt. `old` must
    be there exactly once and `new` not at all, so a variant can never
    silently equal its baseline or repeat wording the baseline already has."""
    body = copy.deepcopy(body)
    [block] = body["system"]
    if block["text"].count(old) != 1:
        raise ValueError(f"not exactly once in the system prompt: {old!r}")
    if new in block["text"]:
        raise ValueError(f"already in the system prompt: {new!r}")
    block["text"] = block["text"].replace(old, new)
    return body


def _tool(body: Body, name: str, description: str) -> Body:
    body = copy.deepcopy(body)
    [tool] = [t for t in body["tools"] if t["name"] == name]
    if tool["description"] == description:
        raise ValueError(f"the description of {name} is unchanged")
    tool["description"] = description
    return body


# Each variant changes one thing from the request the seventh run recorded.
VARIANTS: dict[str, Callable[[Body], Body]] = {
    # The request as the seventh run sent it.
    "now": copy.deepcopy,
    # One piece of the sixth run's wording put back, each on its own.
    "intro6": lambda b: _system(
        b,
        "Someone has called the business, and you are talking with them. You help them put "
        "together",
        "You help the caller put together",
    ),
    "else6": lambda b: _system(
        b, "If they ask about anything else,", "If the caller asks about anything else,"
    ),
    "offmenu6": lambda b: _system(
        b,
        "If they ask for something the menu does not cover,",
        "If the caller asks for something the menu does not cover,",
    ),
    "tool6": lambda b: _tool(
        b,
        "decline_off_menu",
        "The caller asked for something the menu does not cover. The caller is told it "
        "cannot be quoted here, that their current quote is unchanged, and that a person "
        "can help.",
    ),
    # A candidate wording that keeps revision 23: the two rules told apart.
    "apart": lambda b: _system(
        b,
        "so answer it in your reply and do not call decline_off_menu for it.",
        "so answer it in your reply and do not call decline_off_menu for it. A request for "
        "a service, a vehicle or a discount the menu does not list is different: call "
        "decline_off_menu for it.",
    ),
}
MESSAGES = "messages6"
CONTROL = "run6"


def recorded_body(run_dir: Path) -> Body:
    """The request the given run recorded for the primary model's production
    arm at the probed situation."""
    rows = [json.loads(line) for line in (run_dir / "exchanges.jsonl").open(encoding="utf-8")]
    wanted = {
        row["request"]
        for row in rows
        if (row["scenario"], row["model"], row["arm"])
        == (SCENARIO, DEFAULT_PRIMARY_MODEL, "production")
    }
    [request] = wanted
    for line in (run_dir / "requests.jsonl").open(encoding="utf-8"):
        entry = json.loads(line)
        if entry["request"] == request:
            body: Body = entry["body"]
            body.pop("stream", None)  # the client sets it
            return body
    raise ValueError("the recorded request is not in requests.jsonl")


def bodies(now: Body, control: Body) -> dict[str, Body]:
    """Every body the probe sends, built and checked before anything is sent."""
    built = {name: change(now) for name, change in VARIANTS.items()}
    # The seventh run's system prompt and tools with the sixth run's messages: its
    # notes of what was said, which the other variants leave as they are.
    built[MESSAGES] = {**copy.deepcopy(now), "messages": copy.deepcopy(control["messages"])}
    built[CONTROL] = control
    texts = [json.dumps(body, sort_keys=True) for body in built.values()]
    if len(set(texts)) != len(texts):
        raise ValueError("two variants are the same request")
    for name, body in built.items():
        if body["model"] != DEFAULT_PRIMARY_MODEL:
            raise ValueError(f"{name} is not for the primary model")
        if body["messages"][-1]["content"][-1] != now["messages"][-1]["content"][-1]:
            raise ValueError(f"{name} does not end with the probed caller turn")
    return built


def plan(names: Sequence[str], repeats: int | None = None) -> list[tuple[int, str]]:
    """(repeat, variant) in the order sent: the variants take turns, so no
    variant's answers all come before another's."""
    times = REPEATS if repeats is None else repeats
    return [(repeat, name) for repeat in range(times) for name in names]


class Fixed(ClaudeModel):
    """The production adapter, sending one fixed request body."""

    body: Body

    def request_body(self, request: object, view: object) -> Body:
        return copy.deepcopy(self.body)


async def measure(
    transport: GuardedTransport,
    client: anthropic.AsyncAnthropic,
    built: Mapping[str, Body],
    repeats: int | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    menu = load_menu(MENU_PATH)
    request, view = scenario_request(menu, SCENARIO)
    adapter = Fixed(client, menu_view(menu))
    rows: list[dict[str, Any]] = []
    for repeat, name in plan(list(built), repeats):
        reason = transport.refusal(DEFAULT_PRIMARY_MODEL)
        if reason is not None:
            return rows, reason
        adapter.body = built[name]
        sent = transport.sent
        started = time.perf_counter()
        try:
            answer = await adapter.answer(request, view)
            outcome: dict[str, Any] = {
                "ok": True,
                "proposals": [_proposal(p) for p in answer.proposals],
                "reply": answer.reply_text,
            }
        except Exception as exc:  # recorded by type only: SDK messages can carry ids
            outcome = {"ok": False, "error": type(exc).__name__}
        if transport.sent == sent:
            return rows, f"a request was not sent ({outcome.get('error')})"
        if len(transport.exchanges) != transport.sent:
            return rows, "a request was sent without a recorded exchange"
        rows.append(
            {
                "sequence": len(rows),
                "repeat": repeat,
                "scenario": SCENARIO,
                "model": DEFAULT_PRIMARY_MODEL,
                "arm": name,
                "answer_seconds": round(time.perf_counter() - started, 3),
                "outcome": outcome,
            }
        )
        status = transport.exchanges[-1].status
        if status in AUTH_STATUSES:
            return rows, f"the API refused the key (HTTP {status})"
        if status >= 400:
            return rows, f"the API refused a request (HTTP {status})"
    return rows, None


def declines(row: Mapping[str, Any]) -> bool:
    proposals = row["outcome"].get("proposals", [])
    return [p["type"] for p in proposals] == ["DeclineOffMenu"]


def summarize(
    rows: list[dict[str, Any]], transport: GuardedTransport, stopped: str | None
) -> dict[str, Any]:
    variants: dict[str, Any] = {}
    for row in rows:
        mine = variants.setdefault(row["arm"], {"sent": 0, "usable": 0, "declined": 0})
        mine["sent"] += 1
        mine["usable"] += row["outcome"]["ok"]
        mine["declined"] += declines(row)
    return {
        "requests_sent": transport.sent,
        "estimated_dollars": round(transport.dollars, 4),
        "stopped_early": stopped,
        "variants": variants,
    }


def main(
    argv: Sequence[str] | None = None,
    env: Mapping[str, str] = os.environ,
    inner: httpx2.AsyncBaseTransport | None = None,
) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 3:
        print("usage: python -m model_runs.probe OUT_DIR RUN7_DIR RUN6_DIR", file=sys.stderr)
        return 2
    return execute(
        "model_runs.probe",
        Path(args[0]),
        env,
        inner,
        lambda: bodies(recorded_body(Path(args[1])), recorded_body(Path(args[2]))),
        REPEATS,
        MAX_REQUESTS,
        MAX_DOLLARS,
        summarize,
    )


Summarize = Callable[[list[dict[str, Any]], GuardedTransport, str | None], dict[str, Any]]


def execute(
    program: str,
    out_dir: Path,
    env: Mapping[str, str],
    inner: httpx2.AsyncBaseTransport | None,
    build_bodies: Callable[[], dict[str, Body]],
    repeats: int,
    max_requests: int,
    max_dollars: float,
    summary_of: Summarize,
) -> int:
    """One probe from its refusals to its files: it starts only with a clean
    key, an output directory that does not exist, bodies that build, and a
    plan within the request cap, and it writes nothing a check finds the key
    or an API-assigned value in."""
    key = env.get("ANTHROPIC_API_KEY", "")
    refusal = None
    if not key:
        refusal = "ANTHROPIC_API_KEY is not set"
    elif key != key.strip():
        refusal = "ANTHROPIC_API_KEY has leading or trailing whitespace"
    elif out_dir.exists():
        refusal = "OUT_DIR already exists"
    if refusal is not None:
        print(f"{program}: not starting: {refusal}", file=sys.stderr)
        return 2

    transport = GuardedTransport(inner or httpx2.AsyncHTTPTransport(), max_requests, max_dollars)
    try:
        client = create_client(
            key,
            CLIENT_TIMEOUT_SECONDS,
            http_client=anthropic.DefaultAsyncHttpxClient(transport=transport),
        )
        built = build_bodies()
    except (ClientEnvironmentError, ValueError, OSError) as exc:
        print(f"{program}: not starting: {exc}", file=sys.stderr)
        return 2
    if len(plan(list(built), repeats)) > max_requests:
        print(f"{program}: not starting: the plan is over the request cap", file=sys.stderr)
        return 2

    async def run() -> tuple[list[dict[str, Any]], str | None]:
        try:
            return await measure(transport, client, built, repeats)
        finally:
            await client.close()

    rows, stopped = asyncio.run(run())
    summary = summary_of(rows, transport, stopped)
    files, banned = build(rows, transport.exchanges)
    files["summary.json"] = json.dumps(summary, indent=2, sort_keys=True) + "\n"
    try:
        check(files, key, banned)
    except LeakError as exc:
        print(f"{program}: nothing written: {exc}", file=sys.stderr)
        return 1
    write(out_dir, files)
    print(files["summary.json"], end="")
    print(f"{program}: wrote {', '.join(sorted(files))} to {out_dir}")
    return 1 if stopped else 0


if __name__ == "__main__":
    raise SystemExit(main())
