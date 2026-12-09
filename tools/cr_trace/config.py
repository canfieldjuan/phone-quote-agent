"""Configuration for the trace tool, read once from the environment."""

import json
import secrets
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

REPO_ROOT = Path(__file__).resolve().parents[2]

# Attributes of <ConversationRelay> that a run may set. `url` is never settable:
# it is always this run's own WebSocket address.
ALLOWED_TWIML_ATTRIBUTES = frozenset(
    {
        "welcomeGreeting",
        "welcomeGreetingInterruptible",
        "language",
        "ttsProvider",
        "voice",
        "transcriptionProvider",
        "speechModel",
        "eotThreshold",
        "turnMinSilence",
        "turnDetection",
        "includeInPrompt",
        "partialPrompts",
        "partialPromptOnHangup",
        "interruptible",
        "interruptSensitivity",
        "speechTimeout",
        "dtmfDetection",
        "reportInputDuringAgentSpeech",
        "ignoreBackchannel",
        "echoPromptFiltering",
        "preemptible",
        "events",
        "debug",
    }
)

DEFAULT_TWIML_ATTRIBUTES: Mapping[str, str] = {
    "welcomeGreeting": "Trace line connected. Say something when you are ready.",
    "language": "en-US",
    "partialPrompts": "true",
    "includeInPrompt": "turn-state",
    "dtmfDetection": "true",
    "events": "speaker-events tokens-played config-updated",
}


class ConfigError(ValueError):
    """The tool must not start with this configuration."""


@dataclass(frozen=True, slots=True)
class TraceConfig:
    auth_token: str = field(repr=False)
    public_url: str  # https://host[:port][/prefix], no trailing slash
    trace_dir: Path
    listen_port: int
    twiml_attributes: Mapping[str, str]
    run_token: str = field(repr=False)

    @property
    def voice_url(self) -> str:
        return f"{self.public_url}/voice"

    @property
    def action_url(self) -> str:
        return f"{self.public_url}/connect-action"

    @property
    def websocket_url(self) -> str:
        return "wss://" + self.public_url.removeprefix("https://") + f"/ws/{self.run_token}"


def load_config(env: Mapping[str, str], repo_root: Path = REPO_ROOT) -> TraceConfig:
    auth_token = env.get("TWILIO_AUTH_TOKEN", "")
    if not auth_token:
        raise ConfigError("TWILIO_AUTH_TOKEN is not set")

    public_url = env.get("CR_TRACE_PUBLIC_URL", "")
    parts = urlsplit(public_url)
    if parts.scheme != "https" or not parts.hostname:
        raise ConfigError("CR_TRACE_PUBLIC_URL must be an https URL")
    if parts.query or parts.fragment or parts.username or parts.password:
        raise ConfigError("CR_TRACE_PUBLIC_URL must not carry a query, fragment or credentials")
    if public_url.endswith("/"):
        raise ConfigError("CR_TRACE_PUBLIC_URL must not end with a slash")

    raw_dir = env.get("CR_TRACE_DIR", "")
    if not raw_dir or not Path(raw_dir).is_absolute():
        raise ConfigError("CR_TRACE_DIR must be an absolute path")
    trace_dir = Path(raw_dir).resolve()
    if not trace_dir.is_dir():
        raise ConfigError("CR_TRACE_DIR must be an existing directory")
    if trace_dir.is_relative_to(repo_root.resolve()):
        raise ConfigError("CR_TRACE_DIR must be outside the repository: raw traces are private")

    raw_port = env.get("CR_TRACE_LISTEN_PORT", "8791")
    if not raw_port.isascii() or not raw_port.isdigit() or not 1024 <= int(raw_port) <= 65535:
        raise ConfigError("CR_TRACE_LISTEN_PORT must be a port from 1024 to 65535")

    return TraceConfig(
        auth_token=auth_token,
        public_url=public_url,
        trace_dir=trace_dir,
        listen_port=int(raw_port),
        twiml_attributes=_twiml_attributes(env.get("CR_TRACE_TWIML_ATTRS", "")),
        run_token=secrets.token_urlsafe(24),
    )


def _twiml_attributes(raw: str) -> Mapping[str, str]:
    merged = dict(DEFAULT_TWIML_ATTRIBUTES)
    if not raw:
        return merged
    try:
        overrides = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"CR_TRACE_TWIML_ATTRS is not valid JSON: {exc}") from exc
    if type(overrides) is not dict:
        raise ConfigError("CR_TRACE_TWIML_ATTRS must be a JSON object")
    for name, value in overrides.items():
        if name not in ALLOWED_TWIML_ATTRIBUTES:
            raise ConfigError(f"CR_TRACE_TWIML_ATTRS: {name!r} is not a settable attribute")
        if value is None:
            merged.pop(name, None)  # null removes a default, leaving Twilio's own default
        elif type(value) is str:
            merged[name] = value
        else:
            raise ConfigError(f"CR_TRACE_TWIML_ATTRS: {name!r} must be a string or null")
    return merged
