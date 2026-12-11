"""Configuration, read once from the environment when the process starts.

Contract section 7: without the Twilio auth token the process refuses to start.
Section 11: secrets come from the environment and no error message repeats a
configured value.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from urllib.parse import urlsplit

VOICE_PATH = "/voice"
RELAY_PATH = "/relay"

DEFAULT_LISTEN_HOST = "127.0.0.1"
DEFAULT_LISTEN_PORT = 8080


class ConfigError(ValueError):
    """The process must not start with this configuration."""


@dataclass(frozen=True, slots=True)
class Config:
    auth_token: str = field(repr=False)
    public_url: str  # https://host[:port][/prefix]: no trailing slash, query or fragment
    listen_host: str
    listen_port: int

    @property
    def voice_url(self) -> str:
        """The address Twilio signs for the voice webhook."""
        return self.public_url + VOICE_PATH

    @property
    def relay_url(self) -> str:
        """The socket address given to Twilio in the TwiML. Section 7 checks the
        handshake signature against this same form: `wss://`, no trailing slash,
        no parameters."""
        return "wss://" + self.public_url.removeprefix("https://") + RELAY_PATH


def load_config(env: Mapping[str, str]) -> Config:
    auth_token = env.get("TWILIO_AUTH_TOKEN", "")
    if not auth_token:
        raise ConfigError("TWILIO_AUTH_TOKEN is not set")
    if auth_token != auth_token.strip():
        # Such a token never reproduces Twilio's signature, so every request
        # would be refused. Refusing to start says why.
        raise ConfigError("TWILIO_AUTH_TOKEN has leading or trailing whitespace")

    return Config(
        auth_token=auth_token,
        public_url=_public_url(env.get("PHONE_QUOTE_PUBLIC_URL", "")),
        listen_host=env.get("PHONE_QUOTE_LISTEN_HOST", "") or DEFAULT_LISTEN_HOST,
        listen_port=_port(env.get("PHONE_QUOTE_LISTEN_PORT", "")),
    )


def _public_url(raw: str) -> str:
    """Twilio signs the exact address it requests, so every signed address is
    built from this one value and it must have one spelling."""
    # Checked before parsing: urlsplit drops tabs and newlines and strips
    # leading spaces, so a value with them would parse cleanly and still never
    # match the address Twilio signs.
    if any(char.isspace() or not char.isprintable() for char in raw):
        raise ConfigError("PHONE_QUOTE_PUBLIC_URL contains whitespace or a control character")
    parts = urlsplit(raw)
    if parts.scheme != "https" or not parts.hostname:
        raise ConfigError("PHONE_QUOTE_PUBLIC_URL must be an https URL with a host")
    if parts.query or parts.fragment or parts.username or parts.password:
        raise ConfigError("PHONE_QUOTE_PUBLIC_URL must not carry a query, fragment or credentials")
    if raw.endswith(("/", "?", "#")):
        raise ConfigError("PHONE_QUOTE_PUBLIC_URL must not end with a slash or a separator")
    return raw


def _port(raw: str) -> int:
    if not raw:
        return DEFAULT_LISTEN_PORT
    if not raw.isascii() or not raw.isdigit() or int(raw) > 65535:
        raise ConfigError("PHONE_QUOTE_LISTEN_PORT must be a number from 0 to 65535")
    return int(raw)
