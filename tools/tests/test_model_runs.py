"""The measurement tool: it may send only Messages API requests, within caps
fixed in code, with the key read from the environment and written nowhere, and
it writes recordings with every id the API assigned replaced. No test reaches
the network: the guard wraps a fake transport."""

import asyncio
import json

import anthropic
import httpx2
import pytest

import model_runs.__main__ as entry
from model_runs.guard import (
    ASSUMED_INPUT,
    MAX_OUTPUT,
    MESSAGES_URL,
    GuardedTransport,
    Refused,
    cost,
    usage,
)
from model_runs.record import LeakError, Scrubber, build, check
from phone_quote_agent.menu import load_menu
from phone_quote_agent.model_adapter import ClaudeModel, create_client
from phone_quote_agent.model_view import (
    CallerSpeech,
    CurrentQuote,
    ProposalOutcome,
    QuoteRead,
    Reason,
    SelectionView,
    menu_view,
)
from phone_quote_agent.quote_form import Selection
from phone_quote_agent.session import Confirm, Say, SpeechKind, State

FAKE_KEY = "sk-ant-test-model-key-not-a-real-secret"
HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"


@pytest.fixture(autouse=True)
def no_sdk_environment(monkeypatch):
    for name in (
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_BASE_URL",
        "ANTHROPIC_CUSTOM_HEADERS",
    ):
        monkeypatch.delenv(name, raising=False)


def stream(n, *, complete=True, text="Got it.", cache_write=3000, output=20, thinking=False):
    """A Messages stream as the API sends it, with ids unique to request n. With
    `thinking`, it opens with a signed thinking block and a redacted one, whose
    values hold an underscore, as base64url can."""
    usage_start = {
        "input_tokens": 10,
        "cache_creation_input_tokens": cache_write,
        "cache_read_input_tokens": 500,
        "output_tokens": 1,
    }
    first = 2 if thinking else 0
    found = [
        {"type": "message_start", "message": {
            "id": f"msg_test{n:04d}", "type": "message", "role": "assistant", "model": HAIKU,
            "content": [], "stop_reason": None, "stop_sequence": None, "usage": usage_start}},
        {"type": "content_block_start", "index": first, "content_block": {
            "type": "text", "text": ""}},
        {"type": "content_block_delta", "index": first, "delta": {
            "type": "text_delta", "text": text}},
        {"type": "content_block_stop", "index": first},
        {"type": "content_block_start", "index": first + 1, "content_block": {
            "type": "tool_use", "id": f"toolu_test{n:04d}", "name": "set_vehicle_class",
            "input": {}}},
        {"type": "content_block_delta", "index": first + 1, "delta": {
            "type": "input_json_delta", "partial_json": '{"id": "suv"}'}},
        {"type": "content_block_stop", "index": first + 1},
        {"type": "message_delta", "delta": {"stop_reason": "tool_use", "stop_sequence": None},
         "usage": {"output_tokens": output}},
        {"type": "message_stop"},
    ]  # fmt: skip
    if thinking:
        found[1:1] = [
            {"type": "content_block_start", "index": 0, "content_block": {
                "type": "thinking", "thinking": "", "signature": ""}},
            {"type": "content_block_delta", "index": 0, "delta": {
                "type": "thinking_delta", "thinking": "The caller named a vehicle."}},
            {"type": "content_block_delta", "index": 0, "delta": {
                "type": "signature_delta", "signature": f"Sig{n:04d}_part+/="}},
            {"type": "content_block_stop", "index": 0},
            {"type": "content_block_start", "index": 1, "content_block": {
                "type": "redacted_thinking", "data": f"Red{n:04d}_part"}},
            {"type": "content_block_stop", "index": 1},
        ]  # fmt: skip
    if not complete:
        found = found[:3]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in found).encode()


def error_body(n, kind="invalid_request_error"):
    return json.dumps(
        {"type": "error", "error": {"type": kind, "message": "x"}, "request_id": f"req_body{n:04d}"}
    ).encode()


class Inner(httpx2.AsyncBaseTransport):
    """The network, faked. `respond(n, request)` gives (status, body) for the
    nth request, counted from 1."""

    def __init__(self, respond=None):
        self.requests = []
        self._respond = respond or (lambda n, request: (200, stream(n)))

    async def handle_async_request(self, request):
        self.requests.append(request)
        n = len(self.requests)
        status, body = self._respond(n, request)
        kind = "text/event-stream" if status == 200 else "application/json"
        headers = {"content-type": kind, "request-id": f"req_header{n:04d}"}
        return httpx2.Response(status, headers=headers, content=body)


def post(transport, body, url=MESSAGES_URL, method="POST"):
    content = body if isinstance(body, bytes) else json.dumps(body).encode()
    request = httpx2.Request(method, url, content=content)
    return asyncio.run(transport.handle_async_request(request))


# --- the guard -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("GET", MESSAGES_URL),
        ("POST", "https://api.anthropic.com/v1/messages/batches"),
        ("POST", "https://api.anthropic.com/v1/messages/count_tokens"),
        ("POST", "https://api.anthropic.com/v1/models"),
        ("POST", "http://api.anthropic.com/v1/messages"),
        ("POST", "https://api.anthropic.com.example.test/v1/messages"),
        ("POST", "https://proxy.example.test/v1/messages"),
        ("POST", MESSAGES_URL + "?beta=true"),
    ],
)
def test_only_post_to_the_messages_api_is_sent(method, url):
    inner = Inner()
    transport = GuardedTransport(inner, 10, 1.0)
    with pytest.raises(Refused):
        post(transport, {"model": HAIKU}, url, method)
    assert (inner.requests, transport.sent) == ([], 0)
    post(transport, {"model": HAIKU})  # the control: the same guard sends this one
    assert [str(r.url) for r in inner.requests] == [MESSAGES_URL]


@pytest.mark.parametrize(
    "body",
    [{"model": "claude-opus-5-5"}, {"messages": []}, {"model": None}, [HAIKU], b"not json"],
    ids=["unpriced-model", "no-model", "null-model", "not-an-object", "not-json"],
)
def test_a_request_with_no_priced_model_is_not_sent(body):
    inner = Inner()
    with pytest.raises(Refused):
        post(GuardedTransport(inner, 10, 1.0), body)
    assert inner.requests == []


def test_a_base_url_from_the_environment_does_not_move_the_requests(monkeypatch):
    """Contract section 11: the production client gives the host itself, so the
    library's ANTHROPIC_BASE_URL has no effect, and the run measures the API.
    A request to any other address is still stopped by the guard (above)."""
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://proxy.example.test")
    inner = Inner()
    transport = GuardedTransport(inner, 10, 1.0)
    client = create_client(
        FAKE_KEY, 5, http_client=anthropic.DefaultAsyncHttpxClient(transport=transport)
    )
    menu = load_menu(entry.MENU_PATH)
    request, view = entry.scenario_request(menu, "first_turn")
    asyncio.run(ClaudeModel(client, menu_view(menu)).answer(request, view))
    assert ([str(r.url) for r in inner.requests], transport.sent) == ([MESSAGES_URL], 1)


@pytest.mark.parametrize("cap", [0, 1, 2])
def test_the_request_cap_is_exact(cap):
    inner = Inner()
    transport = GuardedTransport(inner, cap, 1.0)
    for _ in range(cap):
        post(transport, {"model": HAIKU})
    with pytest.raises(Refused, match="request cap"):
        post(transport, {"model": HAIKU})
    assert len(inner.requests) == transport.sent == cap


def test_the_spend_cap_admits_a_request_that_could_reach_it_and_not_one_past_it():
    transport = GuardedTransport(Inner(), 10, 0.0)
    bound = transport._bound(SONNET)
    transport.max_dollars = bound
    assert transport.refusal(SONNET) is None
    transport.max_dollars = bound * 0.999999
    assert "spend cap" in transport.refusal(SONNET)
    # Spend so far counts: one response later, the same cap no longer fits.
    transport.max_dollars = bound
    post(transport, {"model": SONNET})
    assert transport.dollars > 0
    assert "spend cap" in transport.refusal(SONNET)


def test_the_largest_input_seen_raises_the_bound():
    inner = Inner(lambda n, request: (200, stream(n, cache_write=4 * ASSUMED_INPUT)))
    transport = GuardedTransport(inner, 10, 100.0)
    before = transport._bound(SONNET)
    post(transport, {"model": SONNET})
    assert transport._bound(SONNET) > before


def test_usage_and_cost_of_a_whole_stream():
    counts, complete = usage(stream(1, cache_write=3000, output=20))
    assert complete
    assert counts == {
        "input_tokens": 10,
        "cache_creation_input_tokens": 3000,
        "cache_read_input_tokens": 500,
        "output_tokens": 20,  # message_delta's cumulative count replaces message_start's
    }
    assert cost(HAIKU, counts, complete) == pytest.approx((0.10 * (3750 + 510) + 0.50 * 20) / 1e6)


def test_a_stream_that_did_not_finish_is_charged_the_most_output():
    counts, complete = usage(stream(1, complete=False))
    assert not complete
    assert cost(SONNET, counts, complete) == pytest.approx(
        (2.00 * (3750 + 510) + 10.00 * MAX_OUTPUT) / 1e6
    )


def test_an_error_body_costs_nothing():
    assert usage(error_body(1)) == ({}, False)
    assert cost(SONNET, {}, False) == 0


def test_a_request_lost_on_the_network_is_counted_and_recorded():
    class Down(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request):
            raise httpx2.ConnectError("down")

    transport = GuardedTransport(Down(), 10, 1.0)
    bound = transport._bound(HAIKU)
    with pytest.raises(httpx2.ConnectError):
        post(transport, {"model": HAIKU})
    assert transport.sent == len(transport.exchanges) == 1
    assert transport.exchanges[0].status == 0
    assert transport.exchanges[0].dollars == transport.dollars == pytest.approx(bound)


class Drops(httpx2.AsyncByteStream):
    """A response body that stops after its first bytes."""

    def __init__(self, first):
        self._first = first

    async def __aiter__(self):
        yield self._first
        raise httpx2.ReadError("connection reset")


def dropping(on):
    """An inner transport whose `on`th response drops after 200 bytes."""

    class Inner2(Inner):
        async def handle_async_request(self, request):
            response = await super().handle_async_request(request)
            if len(self.requests) != on:
                return response
            body = stream(len(self.requests))[:200]
            return httpx2.Response(200, headers=response.headers, stream=Drops(body))

    return Inner2()


def test_a_response_lost_while_its_body_is_read_is_counted_and_recorded():
    transport = GuardedTransport(dropping(on=1), 10, 1.0)
    bound = transport._bound(HAIKU)
    with pytest.raises(httpx2.ReadError):
        post(transport, {"model": HAIKU})
    assert transport.sent == len(transport.exchanges) == 1
    assert (transport.exchanges[0].status, transport.exchanges[0].body) == (0, b"")
    assert transport.exchanges[0].dollars == transport.dollars == pytest.approx(bound)


# --- the recorder --------------------------------------------------------------------


def test_every_value_tied_to_the_account_or_request_is_replaced():
    scrubber = Scrubber()
    events = scrubber.response(stream(7, thinking=True))
    assert events[0]["message"]["id"] == "scrubbed_id_1"
    assert events[1]["content_block"] == {"type": "thinking", "thinking": "", "signature": ""}
    assert events[3]["delta"]["signature"] == "scrubbed_signature_2"
    assert events[5]["content_block"] == {"type": "redacted_thinking", "data": "scrubbed_data_3"}
    assert events[10]["content_block"]["id"] == "scrubbed_id_4"
    assert scrubber.replaced == {
        "msg_test0007", "Sig0007_part+/=", "Red0007_part", "toolu_test0007"}  # fmt: skip
    # No placeholder copies any part of a value, even up to an underscore.
    text = json.dumps(events)
    assert all(part not in text for part in ("msg", "toolu", "Sig0007", "Red0007"))
    error = Scrubber().response(error_body(7))
    assert error["request_id"] == "scrubbed_request_id_1"
    # "data" is replaced only in a redacted_thinking block.
    assert Scrubber().response(b'{"type": "other", "data": "kept"}')["data"] == "kept"
    assert Scrubber().response(b"<html>gateway</html>") == {"unparsed_bytes": 20}


def test_the_check_refuses_the_key_and_any_replaced_value_without_repeating_them():
    with pytest.raises(LeakError) as raised:
        check({"a.jsonl": f"x{FAKE_KEY}x"}, FAKE_KEY, set())
    assert FAKE_KEY not in str(raised.value)
    with pytest.raises(LeakError) as raised:
        check({"a.jsonl": "said msg_test0001 aloud"}, FAKE_KEY, {"msg_test0001"})
    assert "msg_test0001" not in str(raised.value)
    check({"a.jsonl": "clean"}, FAKE_KEY, {"msg_test0001"})  # the control


def test_build_needs_one_exchange_per_row():
    with pytest.raises(ValueError):
        build([{"sequence": 0}], [])


# --- the runner ----------------------------------------------------------------------


def run(tmp_path, capsys, respond=None, env=None, argv=None):
    inner = Inner(respond)
    out = tmp_path / "out"
    code = entry.main(
        [str(out)] if argv is None else argv,
        {"ANTHROPIC_API_KEY": FAKE_KEY} if env is None else env,
        inner,
    )
    seen = capsys.readouterr()
    return code, inner, out, seen.out + seen.err


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_the_plan_fits_the_caps_fixed_in_code():
    assert (entry.MAX_REQUESTS, entry.MAX_DOLLARS) == (600, 3.50)
    assert len(entry.plan()) == 574 <= entry.MAX_REQUESTS
    assert len(entry.SCENARIOS) == 41
    # Item 33 (j): seven situations of revisions 34 and 35, each sent to two
    # models, five times with the production settings and twice with the
    # comparison settings.
    added = list(entry.SCENARIOS)[34:]
    assert len(added) == 7
    assert sum(scenario in added for _, scenario, _, _ in entry.plan()) == 98


def test_a_whole_run_writes_no_key_and_no_id_the_api_assigned(tmp_path, capsys):
    code, inner, out, printed = run(tmp_path, capsys, lambda n, r: (200, stream(n, thinking=True)))
    assert code == 0
    assert len(inner.requests) == len(entry.plan())
    for request in inner.requests:
        assert str(request.url) == MESSAGES_URL
        assert request.headers["authorization"] == f"Bearer {FAKE_KEY}"
    written = {p.name: p.read_text() for p in out.iterdir()}
    assert set(written) == {"requests.jsonl", "exchanges.jsonl", "summary.json"}
    everything = "".join(written.values()) + printed
    assert FAKE_KEY not in everything
    for n in range(1, len(inner.requests) + 1):
        for raw in ("req_header", "msg_test", "toolu_test", "Sig", "Red"):
            assert f"{raw}{n:04d}" not in everything
    rows = lines(out / "exchanges.jsonl")
    assert len(rows) == len(entry.plan()) and all(row["outcome"]["ok"] for row in rows)
    summary = json.loads(written["summary.json"])
    assert summary["requests_sent"] == len(entry.plan()) and summary["stopped_early"] is None
    sent = len(entry.SCENARIOS) * entry.REPEATS["production"]
    assert summary["groups"][f"{SONNET} production"]["sent"] == sent


# Item 29 (e): the primary's comparison is its production settings before
# revision 30; the fallback's is adaptive thinking at low effort.
COMPARISON_SENDS = {
    HAIKU: ({"type": "disabled"}, {"effort": "medium"}),
    SONNET: ({"type": "adaptive"}, {"effort": "low"}),
}


def test_the_production_arm_sends_the_adapters_own_request(tmp_path, capsys):
    """Each situation goes through ClaudeModel.request_body unchanged. The
    comparison arm differs only in thinking and effort, and it does differ:
    no model's comparison request is its production request (contract section
    12 item 29 (e))."""
    code, inner, out, _ = run(tmp_path, capsys)
    assert code == 0
    bodies = {r["request"]: r["body"] for r in lines(out / "requests.jsonl")}
    sent = {(r["scenario"], r["model"], r["arm"]): bodies[r["request"]]
            for r in lines(out / "exchanges.jsonl")}  # fmt: skip
    menu = load_menu(entry.MENU_PATH)
    client = create_client(FAKE_KEY, 5)
    for scenario in entry.SCENARIOS:
        request, view = entry.scenario_request(menu, scenario)
        for model in entry.MODELS:
            adapter = ClaudeModel(client, menu_view(menu), model, model)
            # The SDK adds only the stream flag to the adapter's parameters.
            parameters = json.loads(json.dumps(adapter.request_body(request, view)))
            expected = {**parameters, "stream": True}
            assert sent[(scenario, model, "production")] == expected
            other = sent[(scenario, model, "comparison")]
            assert (other["thinking"], other["output_config"]) == COMPARISON_SENDS[model]
            assert other != expected
            assert {**other, "thinking": None, "output_config": None} == {
                **expected, "thinking": None, "output_config": None}  # fmt: skip
        haiku, sonnet = (sent[(scenario, model, "production")] for model in (HAIKU, SONNET))
        assert {**haiku, "model": None, "thinking": None, "output_config": None} == {
            **sonnet, "model": None, "thinking": None, "output_config": None}  # fmt: skip


def test_the_situations_are_the_ones_named():
    menu = load_menu(entry.MENU_PATH)
    client = create_client(FAKE_KEY, 5)
    request, view = entry.scenario_request(menu, "unversioned_confirm_history")
    body = ClaudeModel(client, menu_view(menu)).request_body(request, view)
    calls = [b for m in body["messages"] for b in m["content"] if b["type"] == "tool_use"]
    assert [(c["name"], c["input"]) for c in calls] == [
        ("set_vehicle_class", {"id": "suv"}),
        ("confirm", {}),
    ]
    request, view = entry.scenario_request(menu, "confirm_read_back")
    last = ClaudeModel(client, menu_view(menu)).request_body(request, view)["messages"][-1]
    texts = [b["text"] for b in last["content"] if b["type"] == "text"]
    assert "read the quote back" in texts[-3] and texts[-1] == "Caller: Yes, that's right."
    assert texts[-2].startswith("(The quote now holds: ")


# Contract section 12 item 15: the state each change-of-mind history reaches
# through the real call session, just before the caller's measured words. A
# call in READ_BACK has heard its read-back in full and said nothing since
# (rule 2).
HISTORIES = {
    "change_vehicle": (State.READ_BACK, Selection("suv", "full", frozenset())),
    "change_package": (State.READ_BACK, Selection("suv", "full", frozenset())),
    "drop_one_add_on": (
        State.READ_BACK,
        Selection("suv", "full", frozenset({"pet_hair", "clay_wax"})),
    ),
    "drop_all_add_ons": (
        State.READ_BACK,
        Selection("suv", "full", frozenset({"pet_hair", "engine_bay", "odor_treatment"})),
    ),
    "two_changes": (State.READ_BACK, Selection("suv", "interior", frozenset())),
    "corrected_vehicle": (State.COLLECTING, Selection("sedan", None, frozenset())),
}


def history(name):
    earlier, caller_text = entry.SCENARIOS[name]
    call = entry.ScriptedCall(load_menu(entry.MENU_PATH))
    for turn in earlier:
        call.turn(turn)
    return call, caller_text


@pytest.mark.parametrize("name", HISTORIES)
def test_each_change_of_mind_history_reaches_its_stated_state(name):
    call, caller_text = history(name)
    state, selection = HISTORIES[name]
    assert (call.session.state, call.session.selection) == (state, selection)
    reads = [e for e in call.session.view if isinstance(e, QuoteRead)]
    if state is State.READ_BACK:
        assert reads[-1].version == call.session.version
    else:
        assert reads == []  # (f): no package yet, so nothing was read back
    call.ask(caller_text)
    assert call.session.selection == selection


def test_the_stale_yes_follows_a_read_back_heard_in_full_and_one_talked_over():
    """(g): the read-back of version 2 is heard in full, a change makes
    version 3, and the caller talks over its read-back before any of it is
    played, then says yes. Neither version can be confirmed."""
    earlier, caller_text = entry.SCENARIOS["stale_yes"]
    for version in (2, 3):
        call = entry.ScriptedCall(load_menu(entry.MENU_PATH))
        *heard, talked_over = earlier
        for turn in heard:
            call.turn(turn)
        assert (call.session.state, call.session.version) == (State.READ_BACK, 2)
        call.turn(talked_over)
        assert talked_over.interrupted
        # Version 3's read-back was sent, then ended by the interrupt unheard.
        assert isinstance(call.session.view[-1], QuoteRead) and call.session.view[-1].version == 3
        assert (call.session.state, call.session.pending_read_back) == (State.COLLECTING, None)
        request = call.ask(caller_text)
        assert call.session.selection == Selection("suv", "exterior", frozenset())
        view = call.session.view
        assert [type(e) for e in view[-3:]] == [QuoteRead, CurrentQuote, CallerSpeech]
        assert view[-3].version == 3
        effects = call.session.on_model_result(
            request.turn, request.attempt, [Confirm(version)], None
        )
        outcome = [e for e in call.session.view if isinstance(e, ProposalOutcome)][-1]
        assert (outcome.accepted, outcome.reason) == (False, Reason.NOTHING_HEARD)
        assert call.session.state is State.COLLECTING
        # The read-back talked over ended unheard, so version 3 is read again.
        assert [e.kind for e in effects if isinstance(e, Say)] == [SpeechKind.READ_BACK]
        assert call.session.view[-1] == QuoteRead(3, SelectionView("suv", "exterior", ()))


def test_an_http_error_skips_the_rest_of_that_situation_and_the_run_goes_on(tmp_path, capsys):
    def respond(n, request):
        body = json.loads(request.content)
        refused = body["model"] == SONNET and body["thinking"] == {"type": "between_tools"}
        last = body["messages"][-1]["content"][-1]["text"]
        if refused and last == "Caller: Okay. The full package, please.":
            return 400, error_body(n)
        return 200, stream(n)

    code, inner, out, printed = run(tmp_path, capsys, respond)
    assert code == 0
    rows = lines(out / "exchanges.jsonl")
    failed = [r for r in rows if r["status"] == 400]
    assert len(failed) == 1 and len(rows) == len(entry.plan()) - 4
    assert failed[0]["outcome"] == {"ok": False, "error": "BadRequestError"}
    assert failed[0]["response"]["request_id"].startswith("scrubbed_request_id_")
    assert "req_body" not in (out / "exchanges.jsonl").read_text()


@pytest.mark.parametrize("status", [401, 403])
def test_a_refused_key_stops_the_run(tmp_path, capsys, status):
    code, inner, out, printed = run(tmp_path, capsys, lambda n, r: (status, error_body(n)))
    assert code == 1 and len(inner.requests) == 1
    assert str(status) in json.loads((out / "summary.json").read_text())["stopped_early"]


def test_the_request_cap_in_code_is_the_one_enforced(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(entry, "MAX_REQUESTS", 3)
    code, inner, out, _ = run(tmp_path, capsys)
    assert code == 1 and len(inner.requests) == 3
    assert "request cap" in json.loads((out / "summary.json").read_text())["stopped_early"]


def test_the_spend_cap_in_code_is_the_one_enforced(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(entry, "MAX_DOLLARS", 0.001)
    code, inner, out, _ = run(tmp_path, capsys)
    assert code == 1 and inner.requests == []
    assert "spend cap" in json.loads((out / "summary.json").read_text())["stopped_early"]


@pytest.mark.parametrize(
    ("env", "named"),
    [
        ({}, "ANTHROPIC_API_KEY is not set"),
        ({"ANTHROPIC_API_KEY": ""}, "ANTHROPIC_API_KEY is not set"),
        ({"ANTHROPIC_API_KEY": f" {FAKE_KEY}"}, "whitespace"),
        ({"ANTHROPIC_API_KEY": f"{FAKE_KEY}\n"}, "whitespace"),
        ({"ANTHROPIC_AUTH_TOKEN": FAKE_KEY}, "ANTHROPIC_API_KEY is not set"),
    ],
    ids=[
        "missing",
        "empty",
        "leading-space",
        "trailing-newline",
        "auth-token-only",
    ],  # fmt: skip
)
def test_it_refuses_to_start_and_sends_nothing(tmp_path, capsys, env, named):
    code, inner, out, printed = run(tmp_path, capsys, env=env)
    assert (code, inner.requests, out.exists()) == (2, [], False)
    assert named in printed and FAKE_KEY not in printed


def test_custom_headers_in_the_environment_refuse_the_run(tmp_path, capsys, monkeypatch):
    """The production client's refusal (contract section 7) stops the run before
    anything is sent or written. The library reads the process environment, so
    the variable is set there; its value is never printed."""
    monkeypatch.setenv("ANTHROPIC_CUSTOM_HEADERS", "X-Probe: probe-value")
    code, inner, out, printed = run(tmp_path, capsys)
    assert (code, inner.requests, out.exists()) == (2, [], False)
    assert "ANTHROPIC_CUSTOM_HEADERS" in printed
    assert "probe-value" not in printed and FAKE_KEY not in printed


@pytest.mark.parametrize("argv", [[], ["a", "b"]], ids=["none", "two"])
def test_it_takes_exactly_one_output_directory(tmp_path, capsys, argv):
    code, inner, _, _ = run(tmp_path, capsys, argv=argv)
    assert (code, inner.requests) == (2, [])


def test_an_existing_output_directory_is_never_written_into(tmp_path, capsys):
    (tmp_path / "out").mkdir()
    code, inner, out, printed = run(tmp_path, capsys)
    assert (code, inner.requests, list(out.iterdir())) == (2, [], [])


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
def test_a_value_that_survives_scrubbing_means_nothing_is_written(tmp_path, capsys, echoed):
    """Text is outside the scrubbed keys, so a whole value the model echoes
    there, or the request id of the response's headers, is not replaced; the
    check on the result still finds it."""
    code, inner, out, printed = run(
        tmp_path, capsys, lambda n, r: (200, stream(n, text=echoed(n), thinking=True))
    )
    assert (code, out.exists()) == (1, False)
    assert "nothing written" in printed and echoed(1) not in printed


def test_a_body_lost_mid_run_is_recorded_and_the_run_goes_on(tmp_path, capsys):
    inner = dropping(on=3)
    out = tmp_path / "out"
    assert entry.main([str(out)], {"ANTHROPIC_API_KEY": FAKE_KEY}, inner) == 0
    capsys.readouterr()
    rows = lines(out / "exchanges.jsonl")
    assert len(rows) == len(inner.requests) == len(entry.plan())
    lost = rows[2]
    assert (lost["status"], lost["outcome"]) == (0, {"ok": False, "error": "APIConnectionError"})
    assert lost["response"] == {"unparsed_bytes": 0}
    # The lost request's row carries its worst-case charge, so the rows add up
    # to the run's estimate.
    assert lost["dollars"] == round(GuardedTransport(Inner(), 1, 1.0)._bound(SONNET), 6)
    summary = json.loads((out / "summary.json").read_text())
    total = sum(row["dollars"] for row in rows)
    assert total == pytest.approx(summary["estimated_dollars"], abs=1e-4)
    assert all(row["status"] == 200 for row in rows if row is not lost)


def test_a_request_with_no_recorded_exchange_stops_the_run_with_rows_still_paired():
    """Never expected of the guard; the runner stops rather than mispair rows."""

    class Forgetful(GuardedTransport):
        async def handle_async_request(self, request):
            response = await super().handle_async_request(request)
            if self.sent == 2:
                self.exchanges.pop()
            return response

    transport = Forgetful(Inner(), 10, 1.0)
    client = create_client(
        FAKE_KEY, 5, http_client=anthropic.DefaultAsyncHttpxClient(transport=transport)
    )
    rows, stopped = asyncio.run(entry.measure(transport, client, load_menu(entry.MENU_PATH)))
    assert stopped == "a request was sent without a recorded exchange"
    assert len(rows) == len(transport.exchanges) == 1
    build(rows, transport.exchanges)  # still pairs
