"""Contract section 12 item 16: the model client's environment (sections 7 and 11).

The model client library reads environment variables of its own. Each test
sets the variable in the process environment, the mapping the library reads,
and each has a control in the same harness: with the server's setting removed
(the `model_adapter` name that holds it, patched), the variable takes effect.
No request leaves the process, and the key is a fake.

The log level and tracing variables are read when the library is loaded or
when the global tracer is set, so those two run in a child process, given an
environment built here."""

import asyncio
import json
import os
import subprocess
import sys

import anthropic
import httpx2
import pytest

from phone_quote_agent import model_adapter
from phone_quote_agent.model_adapter import ClientEnvironmentError, create_client

FAKE_KEY = "sk-ant-test-model-key-not-a-real-secret"
OTHER_CREDENTIAL = "env-credential-never-sent"
MARKER = "caller-words-marker-7f"
API_URL = "https://api.anthropic.com/v1/messages"
ELSEWHERE = "https://elsewhere.example.test"
REMOVED = "UNSET_BY_TEST_7F"  # a variable name no environment here sets

OK_BODY = {
    "id": "msg_test",
    "type": "message",
    "role": "assistant",
    "model": "claude-haiku-5-5",
    "content": [{"type": "text", "text": "Sure."}],
    "stop_reason": "end_turn",
    "stop_sequence": None,
    "usage": {"input_tokens": 1, "output_tokens": 1},
}


def send(api_key: str | None = FAKE_KEY) -> httpx2.Request:
    """One request from the server's client, with the marker as the caller's
    words; the request as it would leave the process."""
    sent: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(request)
        return httpx2.Response(200, json=OK_BODY)

    http = anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(handler))
    client = create_client(api_key, 5, http_client=http)  # type: ignore[arg-type]
    messages = [{"role": "user", "content": MARKER}]
    asyncio.run(client.messages.create(model="claude-haiku-5-5", max_tokens=8, messages=messages))
    assert len(sent) == 1
    return sent[0]


# --- the host --------------------------------------------------------------------------


def test_the_base_url_variable_does_not_move_a_request(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", ELSEWHERE)
    assert str(send().url) == API_URL
    # The control: without the server's host, the variable sends it elsewhere.
    monkeypatch.setattr(model_adapter, "MODEL_HOST", None)
    assert str(send().url) == f"{ELSEWHERE}/v1/messages"


# --- the custom headers ----------------------------------------------------------------

LISTS_A_HEADER = "X-Probe-7f: probe-value-7f"


@pytest.mark.parametrize(
    "value",
    [LISTS_A_HEADER, "", "no colon probe-value-7f"],
    ids=["lists-a-header", "empty", "no-colon"],
)
def test_custom_headers_refuse_the_client_with_any_value(monkeypatch, value):
    monkeypatch.setenv("ANTHROPIC_CUSTOM_HEADERS", value)
    with pytest.raises(ClientEnvironmentError) as refused:
        send()
    message = str(refused.value)
    assert "ANTHROPIC_CUSTOM_HEADERS" in message
    assert "probe-value-7f" not in message and "X-Probe-7f" not in message
    # The control: without the refusal, the client is built, and a listed
    # header goes out on the request.
    monkeypatch.setattr(model_adapter, "CUSTOM_HEADERS_VARIABLE", REMOVED)
    headers = send().headers
    assert ("x-probe-7f" in headers) == (value == LISTS_A_HEADER)


# --- the credentials -------------------------------------------------------------------


def test_the_library_credential_variables_put_nothing_on_a_request(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", OTHER_CREDENTIAL)
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", OTHER_CREDENTIAL)
    monkeypatch.setenv("ANTHROPIC_PROFILE", "probe-profile-7f")
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path))
    headers = send().headers
    assert headers["authorization"] == f"Bearer {FAKE_KEY}"
    assert OTHER_CREDENTIAL not in json.dumps(dict(headers))
    # The control: without the key the server gives, the library takes one
    # from those variables.
    assert OTHER_CREDENTIAL in json.dumps(dict(send(api_key=None).headers))


# --- the log level and the tracing, in a child process ---------------------------------

CHILD = r"""
import asyncio, json, sys

import anthropic, httpx2
from opentelemetry import trace

from phone_quote_agent import model_adapter

mode, removed = sys.argv[1], sys.argv[2] == "removed"
spans = []


class Tracer(trace.Tracer):
    def start_span(self, name, *args, **kwargs):
        spans.append(name)
        return trace.NonRecordingSpan(trace.INVALID_SPAN_CONTEXT)

    def start_as_current_span(self, name, *args, **kwargs):
        return trace.use_span(self.start_span(name), end_on_exit=True)


class Provider(trace.TracerProvider):
    def get_tracer(self, *args, **kwargs):
        return Tracer()


if mode == "trace":
    trace.set_tracer_provider(Provider())
    if removed:
        model_adapter.NO_TRACING = None
elif removed:
    model_adapter.LIBRARY_LOGGERS = ()


def handler(request):
    return httpx2.Response(200, json=json.loads(sys.argv[3]))


http = anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(handler))
client = model_adapter.create_client(sys.argv[4], 5, http_client=http)
messages = [{"role": "user", "content": sys.argv[5]}]
asyncio.run(client.messages.create(model="claude-haiku-5-5", max_tokens=8, messages=messages))
print(json.dumps({"spans": spans}))
"""


def child(mode: str, removed: bool, **variables: str) -> subprocess.CompletedProcess[str]:
    """The child gets an environment built here, never this process's own."""
    env = {"PATH": os.environ.get("PATH", ""), **variables}
    argv = [mode, "removed" if removed else "kept", json.dumps(OK_BODY), FAKE_KEY, MARKER]
    done = subprocess.run(
        [sys.executable, "-c", CHILD, *argv],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return done


def logger_roots(stderr: str) -> set[str]:
    """The top-level logger names in the library's log format,
    `[time - name:line - LEVEL] message`."""
    return {
        line.split(" - ")[1].split(":")[0].split(".")[0]
        for line in stderr.splitlines()
        if line.startswith("[") and line.count(" - ") >= 2
    }


def test_the_log_level_variable_writes_nothing_below_a_warning():
    """Section 11: the two loggers ANTHROPIC_LOG sets write nothing below a
    warning, so nothing at all for a request that succeeds. The child prints
    only to stdout, so its stderr holds only what the loggers write."""
    kept = child("log", removed=False, ANTHROPIC_LOG="debug")
    assert kept.stderr == ""
    assert MARKER not in kept.stdout
    # The control: without the server's logger setting, both loggers write,
    # and the library's debug log holds the caller's words.
    dropped = child("log", removed=True, ANTHROPIC_LOG="debug")
    assert logger_roots(dropped.stderr) == {"anthropic", "httpx2"}
    assert MARKER in dropped.stderr
    assert FAKE_KEY not in dropped.stderr


def test_the_tracing_variables_start_no_span():
    content = {"ANTHROPIC_OPEN_TELEMETRY_TRACES_CONTENT_MODE": "content"}
    kept = child("trace", removed=False, **content)
    assert json.loads(kept.stdout)["spans"] == []
    # The control: without the server's tracing setting, the tracer installed
    # here gets a span for the request.
    dropped = child("trace", removed=True, **content)
    assert len(json.loads(dropped.stdout)["spans"]) == 1
