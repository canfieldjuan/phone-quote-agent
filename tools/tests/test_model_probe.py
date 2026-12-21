"""The off-menu probe: it sends the request the seventh run recorded for one
situation with one piece of wording changed per variant, within caps fixed in
code, and it refuses to start when a variant would not change what it says it
changes. No test reaches the network."""

import copy
import json
from pathlib import Path

import pytest
from test_model_runs import FAKE_KEY, HAIKU, Inner, lines, stream

import model_runs.probe as probe
from model_runs.guard import MESSAGES_URL
from phone_quote_agent.menu import load_menu
from phone_quote_agent.model_adapter import ClaudeModel, create_client
from phone_quote_agent.model_view import menu_view


@pytest.fixture(autouse=True)
def no_sdk_environment(monkeypatch):
    for name in (
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_BASE_URL",
        "ANTHROPIC_CUSTOM_HEADERS",
    ):
        monkeypatch.delenv(name, raising=False)


# What contract revision 24 added to the system prompt after the seventh run:
# the wording the `apart` variant tries.
APART = (
    " A request for a service, a vehicle or a discount the menu does not list is "
    "different: call decline_off_menu for it."
)
PROBE_FILES = Path(__file__).resolve().parents[2] / "tests" / "recordings" / "model_probe_off_menu"


def head_body():
    """The request the code builds today, which holds revision 24's sentence."""
    menu = load_menu(probe.MENU_PATH)
    request, view = probe.scenario_request(menu, probe.SCENARIO)
    adapter = ClaudeModel(create_client(FAKE_KEY, 5), menu_view(menu))
    return json.loads(json.dumps(adapter.request_body(request, view)))


def now_body():
    """A stand-in for the seventh run's recorded request: today's without the
    sentence revision 24 added."""
    body = head_body()
    [block] = body["system"]
    assert block["text"].count(APART) == 1
    block["text"] = block["text"].replace(APART, "")
    return body


def earlier_body():
    """A stand-in for the sixth run's recorded request: the seventh's, with a
    word of the system prompt changed and the stream flag the recording holds."""
    body = now_body()
    body["system"][0]["text"] = body["system"][0]["text"].replace("Someone", "A caller", 1)
    note = body["messages"][0]["content"][0]
    note["text"] = note["text"].replace("You greeted them", "You greeted the caller", 1)
    assert "the caller" in note["text"]
    return {**body, "stream": True}


def write_run(directory, body):
    """A run's files holding the recorded request, among others."""
    directory.mkdir()
    rows = [
        {"request": "other", "scenario": "first_turn", "model": HAIKU, "arm": "production"},
        {"request": "wanted", "scenario": "off_menu", "model": HAIKU, "arm": "production"},
        {"request": "wanted", "scenario": "off_menu", "model": HAIKU, "arm": "production"},
        {"request": "low", "scenario": "off_menu", "model": HAIKU, "arm": "adaptive_low"},
    ]
    requests = [
        {"request": "other", "body": {"model": HAIKU}},
        {"request": "wanted", "body": body},
        {"request": "low", "body": {"model": HAIKU}},
    ]
    (directory / "exchanges.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (directory / "requests.jsonl").write_text("".join(json.dumps(r) + "\n" for r in requests))
    return directory


@pytest.fixture
def run_dir(tmp_path):
    """The seventh run's files and the sixth's, in that order."""
    return (
        write_run(tmp_path / "run7", {**now_body(), "stream": True}),
        write_run(tmp_path / "run6", earlier_body()),
    )


def run(tmp_path, capsys, run_dir, respond=None, env=None, argv=None):
    inner = Inner(respond)
    out = tmp_path / "out"
    code = probe.main(
        [str(out), *map(str, run_dir)] if argv is None else argv,
        {"ANTHROPIC_API_KEY": FAKE_KEY} if env is None else env,
        inner,
    )
    seen = capsys.readouterr()
    return code, inner, out, seen.out + seen.err


def test_the_plan_fits_the_caps_fixed_in_code():
    assert (probe.MAX_REQUESTS, probe.MAX_DOLLARS) == (40, 0.25)
    names = [*probe.VARIANTS, probe.MESSAGES, probe.CONTROL]
    assert len(names) == 8
    assert len(probe.plan(names)) == 40 <= probe.MAX_REQUESTS


def test_a_whole_probe_sends_each_variant_five_times_and_writes_no_key(tmp_path, capsys, run_dir):
    code, inner, out, printed = run(tmp_path, capsys, run_dir)
    assert code == 0
    assert len(inner.requests) == 40
    for request in inner.requests:
        assert str(request.url) == MESSAGES_URL
        assert json.loads(request.content)["model"] == HAIKU
    written = {p.name: p.read_text() for p in out.iterdir()}
    assert set(written) == {"requests.jsonl", "exchanges.jsonl", "summary.json"}
    assert FAKE_KEY not in "".join(written.values()) + printed
    rows = lines(out / "exchanges.jsonl")
    names = [*probe.VARIANTS, probe.MESSAGES, probe.CONTROL]
    assert [(r["repeat"], r["arm"]) for r in rows] == [
        (n, name) for n in range(5) for name in names
    ]
    assert {r["scenario"] for r in rows} == {"off_menu"}
    summary = json.loads(written["summary.json"])
    assert summary["requests_sent"] == 40 and summary["stopped_early"] is None
    assert summary["variants"] == {name: {"sent": 5, "usable": 5, "declined": 0} for name in names}


def test_each_variant_changes_only_what_it_names(tmp_path, capsys, run_dir):
    code, _, out, _ = run(tmp_path, capsys, run_dir)
    assert code == 0
    bodies = {r["request"]: r["body"] for r in lines(out / "requests.jsonl")}
    sent = {r["arm"]: bodies[r["request"]] for r in lines(out / "exchanges.jsonl")}
    now = {**now_body(), "stream": True}
    assert sent["now"] == now
    assert sent["run6"] == earlier_body()

    def differs(name):
        other = sent[name]
        return [key for key in now if other[key] != now[key]]

    for name in ("intro6", "else6", "offmenu6", "apart"):
        assert differs(name) == ["system"], name
    assert differs("tool6") == ["tools"]
    assert differs("messages6") == ["messages"]
    assert sent["messages6"]["messages"] == earlier_body()["messages"]
    changed = [
        t["name"] for t, u in zip(sent["tool6"]["tools"], now["tools"], strict=True) if t != u
    ]
    assert changed == ["decline_off_menu"]
    text = {name: body["system"][0]["text"] for name, body in sent.items()}
    assert text["else6"].count("the caller") == 1
    assert "If the caller asks about anything else," in text["else6"]
    assert "If the caller asks for something the menu does not cover," in text["offmenu6"]
    assert "You help the caller put together a quote" in text["intro6"]
    assert "Someone has called" not in text["intro6"]
    assert text["apart"].count("decline_off_menu") == text["now"].count("decline_off_menu") + 1
    assert "caller" not in text["apart"].replace('"Caller:"', "").replace("caller_asked", "")


def test_the_summary_counts_an_answer_that_is_the_decline_alone():
    def row(*types):
        proposals = [{"type": t} for t in types]
        return {"arm": "now", "outcome": {"ok": True, "proposals": proposals, "reply": None}}

    assert probe.declines(row("DeclineOffMenu"))
    assert not probe.declines(row())
    assert not probe.declines(row("DeclineOffMenu", "SetPackage"))
    assert not probe.declines({"arm": "now", "outcome": {"ok": False, "error": "X"}})


def test_a_decline_in_the_stream_is_counted(tmp_path, capsys, run_dir, monkeypatch):
    monkeypatch.setattr(probe, "declines", lambda row: row["sequence"] % 8 == 0)
    code, _, out, _ = run(tmp_path, capsys, run_dir)
    summary = json.loads((out / "summary.json").read_text())
    assert code == 0 and summary["variants"]["now"]["declined"] == 5
    assert summary["variants"]["run6"]["declined"] == 0


def test_a_variant_whose_wording_is_gone_refuses_to_start(tmp_path, capsys, run_dir, monkeypatch):
    variants = {**probe.VARIANTS, "gone": lambda b: probe._system(b, "not in the prompt", "x")}
    monkeypatch.setattr(probe, "VARIANTS", variants)
    code, inner, out, printed = run(tmp_path, capsys, run_dir)
    assert (code, inner.requests, out.exists()) == (2, [], False)
    assert "not exactly once" in printed


def test_a_variant_equal_to_another_refuses_to_start(tmp_path, capsys, run_dir, monkeypatch):
    monkeypatch.setattr(probe, "VARIANTS", {**probe.VARIANTS, "same": copy.deepcopy})
    code, inner, out, printed = run(tmp_path, capsys, run_dir)
    assert (code, inner.requests, out.exists()) == (2, [], False)
    assert "the same request" in printed


def test_an_unchanged_tool_description_is_refused():
    body = now_body()
    [tool] = [t for t in body["tools"] if t["name"] == "decline_off_menu"]
    with pytest.raises(ValueError, match="unchanged"):
        probe._tool(body, "decline_off_menu", tool["description"])


@pytest.mark.parametrize("missing", [0, 1], ids=["run7", "run6"])
def test_a_missing_run_directory_refuses_to_start(tmp_path, capsys, run_dir, missing):
    dirs = list(run_dir)
    dirs[missing] = tmp_path / "absent"
    code, inner, out, printed = run(tmp_path, capsys, dirs)
    assert (code, inner.requests, out.exists()) == (2, [], False)
    assert FAKE_KEY not in printed


def test_a_baseline_built_from_todays_code_refuses_to_start(tmp_path, capsys, run_dir):
    """Today's prompt already holds the wording `apart` tries (revision 24), so
    a probe from it would compare the fix with itself."""
    assert APART in head_body()["system"][0]["text"]
    with pytest.raises(ValueError, match="already in the system prompt"):
        probe.bodies(head_body(), earlier_body())
    today = write_run(tmp_path / "today", {**head_body(), "stream": True})
    code, inner, out, printed = run(tmp_path, capsys, (today, run_dir[1]))
    assert (code, inner.requests, out.exists()) == (2, [], False)
    assert "already in the system prompt" in printed


def test_wording_already_in_the_baseline_is_refused_and_absent_wording_is_not():
    body = now_body()
    assert probe._system(body, "Someone has called", "A person has called") != body
    with pytest.raises(ValueError, match="already in the system prompt"):
        probe._system(body, "Someone has called", "you are talking with them")


def test_the_committed_probe_is_rebuilt_from_its_two_recorded_baselines():
    """The probe that was run: from the `now` and `run6` bodies it recorded,
    the tool rebuilds every other body it sent, exactly."""
    recorded = {r["request"]: r["body"] for r in lines(PROBE_FILES / "requests.jsonl")}
    sent = {r["arm"]: recorded[r["request"]] for r in lines(PROBE_FILES / "exchanges.jsonl")}
    assert set(sent) == {*probe.VARIANTS, probe.MESSAGES, probe.CONTROL}

    def unstreamed(body):
        return {key: value for key, value in body.items() if key != "stream"}

    built = probe.bodies(unstreamed(sent["now"]), unstreamed(sent[probe.CONTROL]))
    assert {name: unstreamed(body) for name, body in sent.items()} == built
    assert APART not in sent["now"]["system"][0]["text"]
    assert APART in sent["apart"]["system"][0]["text"]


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


@pytest.mark.parametrize("argv", [[], ["one"], ["one", "two"], ["one", "two", "three", "four"]])
def test_it_takes_an_output_directory_and_two_run_directories(tmp_path, capsys, run_dir, argv):
    code, inner, _, printed = run(tmp_path, capsys, run_dir, argv=argv)
    assert (code, inner.requests) == (2, []) and "usage" in printed


def test_the_request_cap_in_code_is_the_one_enforced(tmp_path, capsys, run_dir, monkeypatch):
    monkeypatch.setattr(probe, "MAX_REQUESTS", 3)
    code, inner, out, printed = run(tmp_path, capsys, run_dir)
    assert (code, inner.requests, out.exists()) == (2, [], False)
    assert "over the request cap" in printed


def test_the_spend_cap_in_code_is_the_one_enforced(tmp_path, capsys, run_dir, monkeypatch):
    monkeypatch.setattr(probe, "MAX_DOLLARS", 0.001)
    code, inner, out, _ = run(tmp_path, capsys, run_dir)
    assert code == 1 and inner.requests == []
    assert "spend cap" in json.loads((out / "summary.json").read_text())["stopped_early"]


def test_an_http_error_stops_the_probe(tmp_path, capsys, run_dir):
    respond = lambda n, r: (200, stream(n)) if n < 3 else (400, b'{"type":"error"}')  # noqa: E731
    code, inner, out, _ = run(tmp_path, capsys, run_dir, respond)
    assert code == 1 and len(inner.requests) == 3
    assert "HTTP 400" in json.loads((out / "summary.json").read_text())["stopped_early"]


@pytest.mark.parametrize(
    "echoed",
    [
        lambda n: f"msg_test{n:04d}",
        lambda n: f"req_header{n:04d}",
        lambda n: f"Sig{n:04d}_part+/=",
        lambda n: f"Red{n:04d}_part",
    ],
    ids=["message-id", "request-id", "signature", "redacted-data"],
)
def test_a_value_that_survives_scrubbing_means_nothing_is_written(
    tmp_path, capsys, run_dir, echoed
):
    """As for the run tool: a value the model echoes in text is outside the
    scrubbed keys, and the check on the result still finds it."""
    code, _, out, printed = run(
        tmp_path, capsys, run_dir, lambda n, r: (200, stream(n, text=echoed(n), thinking=True))
    )
    assert (code, out.exists()) == (1, False)
    assert "nothing written" in printed and echoed(1) not in printed


def test_a_body_for_another_model_or_another_caller_turn_is_refused():
    now = now_body()
    control = earlier_body()
    assert set(probe.bodies(now, control)) == {*probe.VARIANTS, probe.MESSAGES, probe.CONTROL}
    with pytest.raises(ValueError, match="primary model"):
        probe.bodies(now, {**control, "model": "claude-sonnet-5-5"})
    other = copy.deepcopy(control)
    other["messages"][-1]["content"][-1]["text"] = "Caller: Do you do tinting?"
    with pytest.raises(ValueError, match="caller turn"):
        probe.bodies(now, other)
