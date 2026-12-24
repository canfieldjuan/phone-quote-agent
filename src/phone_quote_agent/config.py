"""Configuration, read once from the environment when the process starts.

Contract section 7: without the Twilio auth token or the model API key the
process refuses to start, and so it does with a model the adapter has no
request settings for. The reply deadline is configuration with no default in
code. Section 3: the menu is a configuration file. Section 11: secrets come
from the environment and no error message repeats a configured value. The
speech debug setting of section 11 is read here too: on, off, or no start.
"""

from __future__ import annotations

import ipaddress
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urlsplit

from phone_quote_agent.model_adapter import (
    DEFAULT_FALLBACK_MODEL,
    DEFAULT_PRIMARY_MODEL,
    MODEL_SETTINGS,
)
from phone_quote_agent.session import Timing
from phone_quote_agent.speech import WATCHDOG_BASE_SECONDS, WATCHDOG_SECONDS_PER_CHARACTER

VOICE_PATH = "/voice"
RELAY_PATH = "/relay"

DEFAULT_LISTEN_HOST = "127.0.0.1"
DEFAULT_LISTEN_PORT = 8080

# Section 11, the speech debug setting: every value the variable may hold.
# Unset reads as empty. Any other value has no safe reading: taken as off it
# hides a setting the operator meant to turn on, and taken as on it logs
# callers' words the operator may have meant to keep out.
_DEBUG_SPEECH = {"": False, "0": False, "1": True}

# One DNS label: lower-case letters, digits and inner hyphens, 1 to 63 characters.
_DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_NUMBER_LABEL = re.compile(r"[0-9]+|0x[0-9a-f]*")
# A path of RFC 3986 segments: unreserved and sub-delimiter characters, ":" and
# "@", and well-formed percent escapes. Anything else a client would escape
# before requesting, so Twilio would sign a different address.
_PATH = re.compile(r"(?:/(?:[A-Za-z0-9._~!$&'()*+,;=:@-]|%[0-9A-Fa-f]{2})*)*")
# A number of seconds, written as plain decimal digits: no sign, exponent,
# underscore, whitespace, "inf" or "nan", all of which float() would accept.
_SECONDS = re.compile(r"[0-9]+(?:\.[0-9]+)?")


class ConfigError(ValueError):
    """The process must not start with this configuration."""


@dataclass(frozen=True, slots=True)
class ModelConfig:
    """The model adapter's configuration (section 7, D1). The key is the one
    credential the client sends: it is read here and passed explicitly."""

    api_key: str = field(repr=False)
    primary: str
    fallback: str


@dataclass(frozen=True, slots=True)
class Config:
    auth_token: str = field(repr=False)
    public_url: str  # https://host[:port][/prefix]: no trailing slash, query or fragment
    listen_host: str
    listen_port: int
    menu_path: Path
    timing: Timing
    model: ModelConfig
    debug_speech: bool  # section 11: caller, agent and model words in the log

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

    def route_paths(self, suffix: str) -> list[str]:
        """The server paths a route answers at. A proxy that publishes the server
        under the public address's path prefix may or may not strip the prefix,
        so the route answers both with and without it. The server sees the
        request path percent-decoded, so the prefix is decoded here; the signed
        addresses above keep the encoded spelling Twilio requests."""
        prefix = _route_prefix(urlsplit(self.public_url).path)
        return sorted({suffix, prefix + suffix})


def load_config(env: Mapping[str, str]) -> Config:
    auth_token = env.get("TWILIO_AUTH_TOKEN", "")
    if not auth_token:
        raise ConfigError("TWILIO_AUTH_TOKEN is not set")
    if auth_token != auth_token.strip():
        # Such a token never reproduces Twilio's signature, so every request
        # would be refused. Refusing to start says why.
        raise ConfigError("TWILIO_AUTH_TOKEN has leading or trailing whitespace")
    # Read from this variable only: another credential in the environment, such
    # as ANTHROPIC_AUTH_TOKEN, is not this key, and the client never reads one.
    api_key = env.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        raise ConfigError("ANTHROPIC_API_KEY is not set")
    if api_key != api_key.strip():
        raise ConfigError("ANTHROPIC_API_KEY has leading or trailing whitespace")

    return Config(
        auth_token=auth_token,
        public_url=_public_url(env.get("PHONE_QUOTE_PUBLIC_URL", "")),
        listen_host=env.get("PHONE_QUOTE_LISTEN_HOST", "") or DEFAULT_LISTEN_HOST,
        listen_port=_port(env.get("PHONE_QUOTE_LISTEN_PORT", "")),
        menu_path=_menu_path(env.get("PHONE_QUOTE_MENU_PATH", "")),
        timing=Timing(
            # Section 7: 4 seconds, set by the deployment; no default here.
            reply_deadline_seconds=_seconds(env, "PHONE_QUOTE_REPLY_DEADLINE_SECONDS"),
            # 6.2a: configuration, defaulting to the contract's 5 s + 100 ms a character.
            watchdog_base_seconds=_seconds(
                env, "PHONE_QUOTE_WATCHDOG_BASE_SECONDS", default=WATCHDOG_BASE_SECONDS
            ),
            watchdog_seconds_per_character=_seconds(
                env,
                "PHONE_QUOTE_WATCHDOG_SECONDS_PER_CHARACTER",
                default=WATCHDOG_SECONDS_PER_CHARACTER,
                zero_allowed=True,
            ),
        ),
        model=ModelConfig(
            api_key=api_key,
            primary=_model(env, "PHONE_QUOTE_PRIMARY_MODEL", DEFAULT_PRIMARY_MODEL),
            fallback=_model(env, "PHONE_QUOTE_FALLBACK_MODEL", DEFAULT_FALLBACK_MODEL),
        ),
        debug_speech=_debug_speech(env.get("PHONE_QUOTE_DEBUG_SPEECH", "")),
    )


def _debug_speech(raw: str) -> bool:
    setting = _DEBUG_SPEECH.get(raw)
    if setting is None:
        # The same text for every refused value, so it repeats none of it.
        raise ConfigError("PHONE_QUOTE_DEBUG_SPEECH must be 1, 0 or empty")
    return setting


def _model(env: Mapping[str, str], name: str, default: str) -> str:
    """D1: the decided model when not set. Only a model the adapter has request
    settings for is accepted (section 7)."""
    model = env.get(name, "") or default
    if model not in MODEL_SETTINGS:
        supported = ", ".join(sorted(MODEL_SETTINGS))
        raise ConfigError(f"{name} must be a model the adapter supports: {supported}")
    return model


def _public_url(raw: str) -> str:
    """Twilio signs the exact address it requests, and every signed address is
    built from this one value, so it must be written in its one canonical
    spelling: `https://host[:port][/path]`. The value is parsed, the canonical
    form is rebuilt from the parsed parts, and the two must be equal. That
    refuses any other scheme or scheme case, credentials, a query, a fragment,
    stray separators, and the whitespace urlsplit drops or strips. The rebuild
    copies the host, the port and the path, so those are checked on their own."""
    try:
        parts = urlsplit(raw)
        port = parts.port  # raises for a port that is not a number up to 65535
    except ValueError:
        raise ConfigError("PHONE_QUOTE_PUBLIC_URL does not parse with a valid port") from None
    host = parts.hostname
    if host is None or not _canonical_host(host):
        raise ConfigError(
            "PHONE_QUOTE_PUBLIC_URL host must be lower-case DNS labels or an IP address"
        )
    if port == 0:
        raise ConfigError("PHONE_QUOTE_PUBLIC_URL port must be from 1 to 65535")
    if not _PATH.fullmatch(parts.path):
        raise ConfigError("PHONE_QUOTE_PUBLIC_URL path holds a character a client would escape")
    if parts.path.endswith("/") or any(seg in (".", "..") for seg in parts.path.split("/")):
        # A client removes dot segments before it requests (RFC 3986), so the
        # address Twilio signs would differ from this one.
        raise ConfigError("PHONE_QUOTE_PUBLIC_URL path must not end with / or hold . or ..")
    if any(brace in _route_prefix(parts.path) for brace in "{}"):
        # Raw braces are refused above; escaped ones decode to braces, which the
        # router reads as a parameter, so the route would answer other paths.
        raise ConfigError("PHONE_QUOTE_PUBLIC_URL path must not hold { or }, escaped or not")
    netloc = f"[{host}]" if ":" in host else host
    canonical = f"https://{netloc}" + (f":{port}" if port is not None else "") + parts.path
    if raw != canonical:
        raise ConfigError("PHONE_QUOTE_PUBLIC_URL must be exactly https://host[:port][/path]")
    return raw


def _route_prefix(path: str) -> str:
    """The public path as the server sees it: the server matches routes against
    the percent-decoded request path. Twilio signs the encoded spelling."""
    return unquote(path)


def _canonical_host(host: str) -> bool:
    """Lower-case DNS labels, or an IP address in its standard spelling."""
    try:
        return str(ipaddress.ip_address(host)) == host
    except ValueError:
        pass
    labels = host.split(".")
    # A name whose last label is a number is read as an IPv4 address by URL
    # parsers (127.000.0.1, 0x7f.1), so it would be requested as another host.
    if _NUMBER_LABEL.fullmatch(labels[-1]):
        return False
    return all(_DNS_LABEL.fullmatch(label) for label in labels)


def _port(raw: str) -> int:
    if not raw:
        return DEFAULT_LISTEN_PORT
    if not raw.isascii() or not raw.isdigit() or int(raw) > 65535:
        raise ConfigError("PHONE_QUOTE_LISTEN_PORT must be a number from 0 to 65535")
    return int(raw)


def _menu_path(raw: str) -> Path:
    # Read and validated at startup by load_menu (section 3); an unreadable or
    # invalid file refuses to start there.
    if not raw:
        raise ConfigError("PHONE_QUOTE_MENU_PATH is not set")
    return Path(raw)


def _seconds(
    env: Mapping[str, str], name: str, default: float | None = None, zero_allowed: bool = False
) -> float:
    raw = env.get(name, "")
    if not raw:
        if default is None:
            raise ConfigError(f"{name} is not set")
        return default
    if not _SECONDS.fullmatch(raw):
        raise ConfigError(f"{name} must be a number of seconds, such as 4 or 0.5")
    value = float(raw)
    if not math.isfinite(value):
        # Enough digits overflow to inf: a deadline or watchdog that never fires.
        raise ConfigError(f"{name} is too large")
    if value == 0 and not zero_allowed:
        # A zero reply deadline fails every model request, and a zero watchdog
        # base ends every stretch at once, so no read-back is ever promoted.
        raise ConfigError(f"{name} must be more than 0")
    return value
