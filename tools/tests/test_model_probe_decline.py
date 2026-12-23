"""The probe of the tenth run's off-menu finding: four forms of the request
that run recorded, twenty answers each, within caps fixed in code. It refuses
a baseline that is not the tenth run's own file, and a form that would not
change exactly what it names. No test reaches the network."""

import copy
import hashlib
import json

import pytest
from test_model_probe import head_body, write_run
from test_model_runs import FAKE_KEY, HAIKU, Inner, lines, stream

import model_runs.probe_decline as probe
from model_runs.guard import MESSAGES_URL, GuardedTransport

FORMS = ["control", "thinking_low", "prompt", "tool"]


@pytest.fixture(autouse=True)
def no_sdk_environment(monkeypatch):
    for name in (
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_BASE_URL",
        "ANTHROPIC_CUSTOM_HEADERS",
    ):
        monkeypatch.delenv(name, raising=False)


def recorded():
    """A stand-in for the tenth run's recorded request, as a run records it."""
    return {**head_body(), "stream": True}


@pytest.fixture
def run_dir(tmp_path, monkeypatch):
    """A stand-in for the tenth run's files, with the pin set to them."""
    directory = write_run(tmp_path / "run10", recorded())
    digest = hashlib.sha256((directory / "requests.jsonl").read_bytes()).hexdigest()
    monkeypatch.setattr(probe, "RUN10_REQUESTS_SHA256", digest)
    return directory


def run(tmp_path, capsys, run_dir, respond=None, env=None, argv=None):
    inner = Inner(respond)
    out = tmp_path / "out"
    code = probe.main(
        [str(out), str(run_dir)] if argv is None else argv,
        {"ANTHROPIC_API_KEY": FAKE_KEY} if env is None else env,
        inner,
    )
    seen = capsys.readouterr()
    return code, inner, out, seen.out + seen.err


def test_the_plan_is_exactly_the_caps_fixed_in_code():
    assert (probe.REPEATS, probe.MAX_REQUESTS, probe.MAX_DOLLARS) == (20, 80, 0.25)
    assert list(probe.FORMS) == FORMS
    assert len(probe.probe_plan()) == 80 == probe.MAX_REQUESTS


def test_the_pin_is_the_tenth_runs_requests_file():
    assert probe.RUN10_REQUESTS_SHA256 == (
        "21937a2a40f9873f4a5a0a1ee08bc1486c4a66a06692899b7e6f13799721b556"
    )


def test_the_spend_cap_cannot_stop_a_probe_of_requests_this_size():
    """The guard's worst case for 80 requests of the assumed size is under the
    cap, so a stop on spend means the requests were larger than assumed."""
    transport = GuardedTransport(Inner(), probe.MAX_REQUESTS, probe.MAX_DOLLARS)
    assert transport._bound(HAIKU) * probe.MAX_REQUESTS < probe.MAX_DOLLARS


def test_a_whole_probe_sends_each_form_twenty_times_in_turn_and_writes_no_key(
    tmp_path, capsys, run_dir
):
    code, inner, out, printed = run(tmp_path, capsys, run_dir)
    assert code == 0
    assert len(inner.requests) == 80
    for request in inner.requests:
        assert str(request.url) == MESSAGES_URL
        assert json.loads(request.content)["model"] == HAIKU
    written = {p.name: p.read_text() for p in out.iterdir()}
    assert set(written) == {"requests.jsonl", "exchanges.jsonl", "summary.json"}
    assert FAKE_KEY not in "".join(written.values()) + printed
    rows = lines(out / "exchanges.jsonl")
    assert [(r["repeat"], r["arm"]) for r in rows] == [(n, f) for n in range(20) for f in FORMS]
    assert {r["scenario"] for r in rows} == {"off_menu"}
    summary = json.loads(written["summary.json"])
    assert summary["requests_sent"] == 80 and summary["stopped_early"] is None
    assert set(summary["forms"]) == set(FORMS)
    for counts in summary["forms"].values():
        # The stand-in answer calls set_vehicle_class, which is not a decline.
        assert (counts["sent"], counts["usable"], counts["other_calls"]) == (20, 20, 20)
        assert (counts["declined"], counts["no_call"]) == (0, 0)
    # No form declined, the control included: reproduced, and no candidate.
    assert summary["reading"] == {"complete": True, "finding_reproduced": True, "candidates": []}


def declining(n):
    """The stand-in stream with decline_off_menu as its only tool call."""
    body = stream(n).replace(b"set_vehicle_class", b"decline_off_menu")
    return body.replace(json.dumps('{"id": "suv"}').encode(), json.dumps("{}").encode())


def test_answers_read_from_the_wire_make_the_reading(tmp_path, capsys, run_dir):
    """The thinking form declines every time, the tool form all but once, and
    the others never: one candidate, from the answers as the adapter reads
    them."""
    seen = {"tool": 0}

    def respond(n, request):
        body = json.loads(request.content)
        if body["thinking"] == {"type": "adaptive"}:
            return 200, declining(n)
        if probe.IN_TOOL in json.dumps(body["tools"]):
            seen["tool"] += 1
            return 200, declining(n) if seen["tool"] > 1 else stream(n)
        return 200, stream(n)

    code, _, out, _ = run(tmp_path, capsys, run_dir, respond)
    summary = json.loads((out / "summary.json").read_text())
    assert code == 0
    assert {name: c["declined"] for name, c in summary["forms"].items()} == {
        "control": 0,
        "thinking_low": 20,
        "prompt": 0,
        "tool": 19,
    }
    assert summary["reading"] == {
        "complete": True,
        "finding_reproduced": True,
        "candidates": ["thinking_low"],
    }


def test_the_control_is_the_recorded_request_and_each_form_changes_only_what_it_names(
    tmp_path, capsys, run_dir
):
    code, _, out, _ = run(tmp_path, capsys, run_dir)
    assert code == 0
    bodies = {r["request"]: r["body"] for r in lines(out / "requests.jsonl")}
    sent = {r["arm"]: bodies[r["request"]] for r in lines(out / "exchanges.jsonl")}
    control = recorded()
    assert sent["control"] == control

    def differs(name):
        return sorted(key for key in control if sent[name][key] != control[key])

    assert all(set(sent[name]) == set(control) for name in FORMS)
    assert differs("thinking_low") == ["output_config", "thinking"]
    assert control["thinking"] == {"type": "disabled"}
    assert control["output_config"] == {"effort": "medium"}
    assert sent["thinking_low"]["thinking"] == {"type": "adaptive"}
    assert sent["thinking_low"]["output_config"] == {"effort": "low"}
    assert differs("prompt") == ["system"]
    before, after = control["system"][0]["text"], sent["prompt"]["system"][0]["text"]
    assert after == before.replace(probe.OFF_MENU_RULE, probe.OFF_MENU_RULE + probe.IN_PROMPT)
    assert len(after) == len(before) + len(probe.IN_PROMPT)
    assert differs("tool") == ["tools"]
    changed = [
        (new["name"], new["description"][len(old["description"]) :])
        for new, old in zip(sent["tool"]["tools"], control["tools"], strict=True)
        if new != old
    ]
    assert changed == [("decline_off_menu", probe.IN_TOOL)]
    # Revision 23: neither added sentence speaks of the person in the third person.
    assert "caller" not in (probe.IN_PROMPT + probe.IN_TOOL).lower()


def test_files_that_are_not_the_tenth_runs_refuse_to_start(tmp_path, capsys, run_dir):
    other = recorded()
    other["system"][0]["text"] += " "
    changed = write_run(tmp_path / "changed", other)
    code, inner, out, printed = run(tmp_path, capsys, changed)
    assert (code, inner.requests, out.exists()) == (2, [], False)
    assert "not the tenth run's" in printed
    code, inner, out, _ = run(tmp_path, capsys, tmp_path / "absent")
    assert (code, inner.requests, out.exists()) == (2, [], False)


def test_a_baseline_without_the_production_settings_refuses_the_thinking_form():
    body = head_body()
    assert probe.bodies(body)["thinking_low"] != body
    for key, value in [("thinking", {"type": "adaptive"}), ("output_config", {"effort": "low"})]:
        with pytest.raises(ValueError, match="thinking disabled at medium effort"):
            probe.bodies({**body, key: value})
    with pytest.raises(ValueError, match="thinking disabled at medium effort"):
        probe.bodies({k: v for k, v in body.items() if k != "thinking"})


def test_a_baseline_that_already_holds_an_added_sentence_is_refused():
    body = head_body()
    held = copy.deepcopy(body)
    held["system"][0]["text"] = held["system"][0]["text"].replace(
        probe.OFF_MENU_RULE, probe.OFF_MENU_RULE + probe.IN_PROMPT
    )
    with pytest.raises(ValueError, match="already in the system prompt"):
        probe.bodies(held)
    gone = copy.deepcopy(body)
    gone["system"][0]["text"] = gone["system"][0]["text"].replace(probe.OFF_MENU_RULE, "")
    with pytest.raises(ValueError, match="not exactly once"):
        probe.bodies(gone)
    held = copy.deepcopy(body)
    [tool] = [t for t in held["tools"] if t["name"] == "decline_off_menu"]
    tool["description"] += probe.IN_TOOL
    with pytest.raises(ValueError, match="already in the description"):
        probe.bodies(held)


def test_a_body_for_another_model_or_a_form_equal_to_the_control_is_refused(monkeypatch):
    body = head_body()
    with pytest.raises(ValueError, match="primary model"):
        probe.bodies({**body, "model": "claude-sonnet-5-5"})
    monkeypatch.setattr(probe, "FORMS", {**probe.FORMS, "same": copy.deepcopy})
    with pytest.raises(ValueError, match="same request as the control"):
        probe.bodies(body)
    moved = {**probe.FORMS, "control": lambda b: {**b, "max_tokens": b["max_tokens"] + 1}}
    monkeypatch.setattr(probe, "FORMS", moved)
    with pytest.raises(ValueError, match="control is not the recorded request"):
        probe.bodies(body)


def counts(declined, sent=20):
    return {"sent": sent, "declined": declined}


@pytest.mark.parametrize(
    ("declined", "reproduced", "candidates"),
    [
        # Twenty of twenty is a candidate; nineteen is not.
        ({"control": 8, "thinking_low": 20, "prompt": 19, "tool": 0}, True, ["thinking_low"]),
        ({"control": 19, "thinking_low": 20, "prompt": 20, "tool": 20}, True, FORMS[1:]),
        ({"control": 0, "thinking_low": 19, "prompt": 19, "tool": 19}, True, []),
        # A control that passes all twenty settles nothing.
        ({"control": 20, "thinking_low": 20, "prompt": 20, "tool": 20}, False, []),
        ({"control": 20, "thinking_low": 0, "prompt": 20, "tool": 3}, False, []),
    ],
)
def test_the_reading_rule(declined, reproduced, candidates):
    forms = {name: counts(n) for name, n in declined.items()}
    assert probe.reading(forms) == {
        "complete": True,
        "finding_reproduced": reproduced,
        "candidates": candidates,
    }


def test_nothing_is_read_from_a_probe_that_stopped_early():
    nothing = {"complete": False, "finding_reproduced": None, "candidates": []}
    forms = {name: counts(20) for name in FORMS}
    assert probe.reading({**forms, "tool": counts(19, sent=19)}) == nothing
    assert probe.reading({name: forms[name] for name in FORMS[:3]}) == nothing
    assert probe.reading({}) == nothing


def test_the_summary_sorts_each_answer_by_its_tool_calls():
    def row(arm, seconds, *types, ok=True):
        outcome = {"ok": True, "proposals": [{"type": t} for t in types], "reply": None}
        if not ok:
            outcome = {"ok": False, "error": "X"}
        return {"arm": arm, "answer_seconds": seconds, "outcome": outcome}

    rows = [
        row("control", 0.5, "DeclineOffMenu"),
        row("control", 0.7),
        row("control", 0.9, "DeclineOffMenu", "SetPackage"),
        row("control", 1.1, "SetPackage"),
        row("control", 9.0, ok=False),
    ]
    transport = GuardedTransport(Inner(), 80, 0.25)
    summary = probe.summarize(rows, transport, "stopped")
    assert summary["forms"] == {
        "control": {
            "sent": 5,
            "usable": 4,
            "declined": 1,
            "no_call": 1,
            "other_calls": 2,
            "median_answer_seconds": 0.9,
        }
    }
    assert summary["stopped_early"] == "stopped"
    assert summary["reading"]["complete"] is False


@pytest.mark.parametrize(
    ("env", "named"),
    [
        ({}, "ANTHROPIC_API_KEY is not set"),
        ({"ANTHROPIC_API_KEY": f"{FAKE_KEY}\n"}, "whitespace"),
    ],
)
def test_it_refuses_to_start_without_a_clean_key(tmp_path, capsys, run_dir, env, named):
    code, inner, out, printed = run(tmp_path, capsys, run_dir, env=env)
    assert (code, inner.requests, out.exists()) == (2, [], False)
    assert named in printed and FAKE_KEY not in printed


def test_an_existing_output_directory_is_never_written_into(tmp_path, capsys, run_dir):
    (tmp_path / "out").mkdir()
    code, inner, out, _ = run(tmp_path, capsys, run_dir)
    assert (code, inner.requests, list(out.iterdir())) == (2, [], [])


@pytest.mark.parametrize("argv", [[], ["one"], ["one", "two", "three"]])
def test_it_takes_an_output_directory_and_the_run_directory(tmp_path, capsys, run_dir, argv):
    code, inner, _, printed = run(tmp_path, capsys, run_dir, argv=argv)
    assert (code, inner.requests) == (2, []) and "usage" in printed


@pytest.mark.parametrize(("cap", "starts"), [(79, False), (80, True)])
def test_the_request_cap_in_code_is_the_one_enforced(
    tmp_path, capsys, run_dir, monkeypatch, cap, starts
):
    monkeypatch.setattr(probe, "MAX_REQUESTS", cap)
    code, inner, out, printed = run(tmp_path, capsys, run_dir)
    if starts:
        assert (code, len(inner.requests)) == (0, 80)
    else:
        assert (code, inner.requests, out.exists()) == (2, [], False)
        assert "over the request cap" in printed


def test_the_guard_sends_no_request_past_the_cap(tmp_path, capsys, run_dir, monkeypatch):
    """A plan longer than the cap that reached the guard would stop at it."""
    monkeypatch.setattr(probe, "REPEATS", 21)
    code, inner, out, printed = run(tmp_path, capsys, run_dir)
    assert (code, inner.requests, out.exists()) == (2, [], False)
    assert "over the request cap" in printed


def test_the_spend_cap_in_code_is_the_one_enforced(tmp_path, capsys, run_dir, monkeypatch):
    transport = GuardedTransport(Inner(), 80, 1.0)
    bound = transport._bound(HAIKU)
    # Under one request's worst case, nothing is sent.
    monkeypatch.setattr(probe, "MAX_DOLLARS", bound * 0.999)
    code, inner, out, _ = run(tmp_path, capsys, run_dir)
    assert code == 1 and inner.requests == []
    summary = json.loads((out / "summary.json").read_text())
    assert "spend cap" in summary["stopped_early"]
    assert summary["reading"]["complete"] is False


def test_the_spend_cap_admits_the_request_that_could_reach_it(
    tmp_path, capsys, run_dir, monkeypatch
):
    transport = GuardedTransport(Inner(), 80, 1.0)
    monkeypatch.setattr(probe, "MAX_DOLLARS", transport._bound(HAIKU))
    code, inner, _, _ = run(tmp_path, capsys, run_dir)
    assert code == 1 and len(inner.requests) == 1


def test_an_http_error_stops_the_probe(tmp_path, capsys, run_dir):
    respond = lambda n, r: (200, stream(n)) if n < 3 else (400, b'{"type":"error"}')  # noqa: E731
    code, inner, out, _ = run(tmp_path, capsys, run_dir, respond)
    assert code == 1 and len(inner.requests) == 3
    assert "HTTP 400" in json.loads((out / "summary.json").read_text())["stopped_early"]


def test_a_value_that_survives_scrubbing_means_nothing_is_written(tmp_path, capsys, run_dir):
    echoed = lambda n: f"Sig{n:04d}_part+/="  # noqa: E731
    code, _, out, printed = run(
        tmp_path, capsys, run_dir, lambda n, r: (200, stream(n, text=echoed(n), thinking=True))
    )
    assert (code, out.exists()) == (1, False)
    assert "nothing written" in printed and echoed(1) not in printed
