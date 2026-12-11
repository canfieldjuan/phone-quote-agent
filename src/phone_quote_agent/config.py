"""Configuration, read once from the environment when the process starts.

Contract section 7: without the Twilio auth token the process refuses to start.
Section 11: secrets come from the environment and no error message repeats a
configured value.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from urllib.parse import unquote, urlsplit

VOICE_PATH = "/voice"
RELAY_PATH = "/relay"

DEFAULT_LISTEN_HOST = "127.0.0.1"
DEFAULT_LISTEN_PORT = 8080

# One DNS label: lower-case letters, digits and inner hyphens, 1 to 63 characters.
_DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_NUMBER_LABEL = re.compile(r"[0-9]+|0x[0-9a-f]*")
# A path of RFC 3986 segments: unreserved and sub-delimiter characters, ":" and
# "@", and well-formed percent escapes. Anything else a client would escape
# before requesting, so Twilio would sign a different address.
_PATH = re.compile(r"(?:/(?:[A-Za-z0-9._~!$&'()*+,;=:@-]|%[0-9A-Fa-f]{2})*)*")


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

    return Config(
        auth_token=auth_token,
        public_url=_public_url(env.get("PHONE_QUOTE_PUBLIC_URL", "")),
        listen_host=env.get("PHONE_QUOTE_LISTEN_HOST", "") or DEFAULT_LISTEN_HOST,
        listen_port=_port(env.get("PHONE_QUOTE_LISTEN_PORT", "")),
    )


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
