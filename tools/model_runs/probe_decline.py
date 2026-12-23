"""A probe of the finding of the tenth recorded model run: at `off_menu` the
primary model declined in its own words in three of five production answers
and did not call decline_off_menu (sequences 182, 226 and 270).

Four forms of one request, twenty answers each, the forms taking turns:

- `control`: the request the tenth run recorded for that situation, as sent.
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

The baseline is read from the tenth run's own files, which must be the files
that run wrote: RUN10_DIR's requests.jsonl is refused unless its sha256 is the
one fixed below. Nothing here changes the call: the forms exist only in this
tool, and their answers are evidence for the next contract revision, not
recordings the replay tests read.

    python -m model_runs.probe_decline OUT_DIR RUN10_DIR

OUT_DIR must not exist. The key is read from ANTHROPIC_API_KEY, as the run
tool reads it.
"""

from __future__ import annotations

import copy
import hashlib
import os
import statistics
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import httpx2

from model_runs.guard import GuardedTransport
from model_runs.probe import Body, _system, _tool, declines, execute, plan, recorded_body
from phone_quote_agent.model_adapter import DEFAULT_PRIMARY_MODEL

REPEATS = 20
MAX_REQUESTS = 80
MAX_DOLLARS = 0.25
# sha256 of the requests.jsonl the tenth run wrote.
RUN10_REQUESTS_SHA256 = "21937a2a40f9873f4a5a0a1ee08bc1486c4a66a06692899b7e6f13799721b556"

CONTROL = "control"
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
    "thinking_low": _thinking_low,
    "prompt": lambda b: _system(b, OFF_MENU_RULE, OFF_MENU_RULE + IN_PROMPT),
    "tool": lambda b: _described(b, "decline_off_menu", IN_TOOL),
}


def probe_plan() -> list[tuple[int, str]]:
    """(repeat, form) in the order sent: the forms take turns."""
    return plan(list(FORMS), REPEATS)


def baseline(run_dir: Path) -> Body:
    """The tenth run's recorded request, from the files that run wrote."""
    digest = hashlib.sha256((run_dir / "requests.jsonl").read_bytes()).hexdigest()
    if digest != RUN10_REQUESTS_SHA256:
        raise ValueError("RUN10_DIR's requests.jsonl is not the tenth run's")
    return recorded_body(run_dir)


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
        "reading": reading(forms),
    }


def reading(forms: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """The rule of this module's docstring, applied. Nothing is read from a
    probe that did not get every answer of every form."""

    def passed(name: str) -> bool:
        return forms[name]["sent"] == REPEATS and forms[name]["declined"] == REPEATS

    if set(forms) != set(FORMS) or any(forms[name]["sent"] != REPEATS for name in FORMS):
        return {"complete": False, "finding_reproduced": None, "candidates": []}
    reproduced = not passed(CONTROL)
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
        lambda: bodies(baseline(Path(args[1]))),
        REPEATS,
        MAX_REQUESTS,
        MAX_DOLLARS,
        summarize,
    )


if __name__ == "__main__":
    raise SystemExit(main())
