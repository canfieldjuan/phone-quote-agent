"""Contract section 12 item 8: a missing auth token refuses to start. Run as the
real process, `python -m phone_quote_agent`.

The child gets a minimal environment built here, never this process's own, so
a token set in the developer's shell cannot make the refusal test start a
server."""

import os
import subprocess
import sys
import threading

import pytest

TOKEN = "test-auth-token-not-a-real-secret"
GOOD = {
    "TWILIO_AUTH_TOKEN": TOKEN,
    "PHONE_QUOTE_PUBLIC_URL": "https://quote.example.test",
    "PHONE_QUOTE_LISTEN_HOST": "127.0.0.1",
    "PHONE_QUOTE_LISTEN_PORT": "0",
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
    ],
    ids=["token-missing", "token-empty", "public-url-missing"],
)
def test_bad_configuration_exits_before_listening(changes, named):
    done = subprocess.run(COMMAND, env=_env(**changes), capture_output=True, text=True, timeout=30)
    assert done.returncode == 2
    assert named in done.stderr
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
