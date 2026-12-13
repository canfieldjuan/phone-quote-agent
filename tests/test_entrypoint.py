"""Contract section 12 item 8: a missing auth token refuses to start. So do a
missing model API key, a model the adapter does not support, a missing reply
deadline and ANTHROPIC_CUSTOM_HEADERS set (section 7), and a missing or
invalid menu (section 3). Run as the real process, `python -m phone_quote_agent`.

The child gets a minimal environment built here, never this process's own, so
a token set in the developer's shell cannot make the refusal test start a
server."""

import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

TOKEN = "test-auth-token-not-a-real-secret"
MODEL_KEY = "sk-ant-test-model-key-not-a-real-secret"
MENU = Path(__file__).resolve().parent.parent / "config" / "menu.json"
GOOD = {
    "TWILIO_AUTH_TOKEN": TOKEN,
    "ANTHROPIC_API_KEY": MODEL_KEY,
    "PHONE_QUOTE_PUBLIC_URL": "https://quote.example.test",
    "PHONE_QUOTE_LISTEN_HOST": "127.0.0.1",
    "PHONE_QUOTE_LISTEN_PORT": "0",
    "PHONE_QUOTE_MENU_PATH": str(MENU),
    "PHONE_QUOTE_REPLY_DEADLINE_SECONDS": "4",
}
COMMAND = [sys.executable, "-m", "phone_quote_agent"]
STARTED = "Uvicorn running on"


def _env(**changes) -> dict[str, str]:
    env = {"PATH": os.environ.get("PATH", ""), **GOOD}
    for name, value in changes.items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value
    return env


@pytest.mark.parametrize(
    ("changes", "named"),
    [
        ({"TWILIO_AUTH_TOKEN": None}, "TWILIO_AUTH_TOKEN"),
        ({"TWILIO_AUTH_TOKEN": ""}, "TWILIO_AUTH_TOKEN"),
        ({"PHONE_QUOTE_PUBLIC_URL": None}, "PHONE_QUOTE_PUBLIC_URL"),
        ({"PHONE_QUOTE_REPLY_DEADLINE_SECONDS": None}, "PHONE_QUOTE_REPLY_DEADLINE_SECONDS"),
        ({"PHONE_QUOTE_MENU_PATH": None}, "PHONE_QUOTE_MENU_PATH"),
        ({"ANTHROPIC_API_KEY": None}, "ANTHROPIC_API_KEY"),
        ({"ANTHROPIC_API_KEY": None, "ANTHROPIC_AUTH_TOKEN": MODEL_KEY}, "ANTHROPIC_API_KEY"),
        ({"PHONE_QUOTE_FALLBACK_MODEL": "claude-opus-5-5"}, "PHONE_QUOTE_FALLBACK_MODEL"),
    ],
    ids=[
        "token-missing",
        "token-empty",
        "public-url-missing",
        "deadline-missing",
        "menu-unset",
        "model-key-missing",
        "auth-token-is-not-the-key",
        "unsupported-model",
    ],
)
def test_bad_configuration_exits_before_listening(changes, named):
    done = subprocess.run(COMMAND, env=_env(**changes), capture_output=True, text=True, timeout=30)
    assert done.returncode == 2
    assert named in done.stderr
    assert STARTED not in done.stderr + done.stdout


@pytest.mark.parametrize(
    "value",
    ["X-Probe-7f: probe-value-7f", "", "no colon probe-value-7f"],
    ids=["lists-a-header", "empty", "no-colon"],
)
def test_custom_headers_in_the_environment_exit_before_listening(value):
    """Section 7 and evidence 16: with ANTHROPIC_CUSTOM_HEADERS set, with any
    value, the process does not start, and the error never repeats the value.
    The control is the good configuration below, which starts."""
    env = _env(ANTHROPIC_CUSTOM_HEADERS=value)
    done = subprocess.run(COMMAND, env=env, capture_output=True, text=True, timeout=30)
    assert done.returncode == 2
    assert "ANTHROPIC_CUSTOM_HEADERS" in done.stderr
    assert "probe-value-7f" not in done.stderr and "X-Probe-7f" not in done.stderr
    assert STARTED not in done.stderr + done.stdout


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (None, "cannot read menu file"),
        ("{", "menu"),
        ('{"vehicle_classes": []}', "menu"),
    ],
    ids=["no-file", "not-json", "not-a-menu"],
)
def test_a_menu_that_cannot_be_used_exits_before_listening(tmp_path, content, reason):
    menu = tmp_path / "menu.json"
    if content is not None:
        menu.write_text(content, encoding="utf-8")
    done = subprocess.run(
        COMMAND,
        env=_env(PHONE_QUOTE_MENU_PATH=str(menu)),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert done.returncode == 2
    assert reason in done.stderr
    assert STARTED not in done.stderr + done.stdout


def test_good_configuration_starts_listening():
    """The control for the refusals: the same command with a token serves."""
    process = subprocess.Popen(
        COMMAND, env=_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    killer = threading.Timer(30, process.kill)  # readline must not block the suite forever
    killer.start()
    seen: list[str] = []
    try:
        assert process.stderr is not None
        for line in process.stderr:
            seen.append(line)
            if STARTED in line:
                break
    finally:
        killer.cancel()
        process.terminate()
        process.communicate(timeout=10)
    assert any(STARTED in line for line in seen), seen
    assert TOKEN not in "".join(seen)
    assert MODEL_KEY not in "".join(seen)


def test_the_server_answers_with_the_configured_models_and_key(monkeypatch):
    """The wiring, in process: `main` builds the client from the key the
    configuration read, with no retries and the reply deadline as its timeout,
    and the adapter sends attempt 1 to the primary and attempt 2 to the
    fallback configured."""
    from phone_quote_agent import __main__ as entry
    from phone_quote_agent.model_adapter import ClaudeModel
    from phone_quote_agent.model_view import CallerSpeech
    from phone_quote_agent.session import RequestModel

    built = {}
    monkeypatch.setattr(entry, "create_app", lambda config, menu, model: built.update(model=model))
    monkeypatch.setattr(entry.uvicorn, "run", lambda app, **kwargs: None)
    env = {
        **GOOD,
        "PHONE_QUOTE_PRIMARY_MODEL": "claude-sonnet-5-5",
        "PHONE_QUOTE_FALLBACK_MODEL": "claude-haiku-5-5",
        "PHONE_QUOTE_REPLY_DEADLINE_SECONDS": "3.5",
    }
    assert entry.main(env) == 0
    model = built["model"]
    assert isinstance(model, ClaudeModel)
    view = (CallerSpeech(1, "Hi."),)
    assert [model.request_body(RequestModel(1, a, "Hi."), view)["model"] for a in (1, 2)] == [
        "claude-sonnet-5-5",
        "claude-haiku-5-5",
    ]
    client = model._client
    assert (client.api_key, client.max_retries, client.timeout) == (MODEL_KEY, 0, 3.5)
