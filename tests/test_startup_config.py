"""Configuration read at startup. Contract section 7: no Twilio auth token, no
start. The public address is the one every signed address is built from."""

import pytest

from phone_quote_agent.config import (
    DEFAULT_LISTEN_HOST,
    DEFAULT_LISTEN_PORT,
    ConfigError,
    load_config,
)

TOKEN = "test-auth-token-not-a-real-secret"
GOOD = {"TWILIO_AUTH_TOKEN": TOKEN, "PHONE_QUOTE_PUBLIC_URL": "https://quote.example.test"}


def _env(**changes):
    env = dict(GOOD)
    for name, value in changes.items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value
    return env


def test_a_good_environment_loads():
    config = load_config(GOOD)
    assert config.auth_token == TOKEN
    assert config.voice_url == "https://quote.example.test/voice"
    assert config.relay_url == "wss://quote.example.test/relay"
    assert (config.listen_host, config.listen_port) == (DEFAULT_LISTEN_HOST, DEFAULT_LISTEN_PORT)


@pytest.mark.parametrize(
    ("public_url", "voice_url", "relay_url"),
    [
        (
            "https://quote.example.test:8443",
            "https://quote.example.test:8443/voice",
            "wss://quote.example.test:8443/relay",
        ),
        (
            "https://quote.example.test/edge",
            "https://quote.example.test/edge/voice",
            "wss://quote.example.test/edge/relay",
        ),
        (
            "https://example.test:8443/prefix",
            "https://example.test:8443/prefix/voice",
            "wss://example.test:8443/prefix/relay",
        ),
        ("https://example.test", "https://example.test/voice", "wss://example.test/relay"),
        (
            "https://example.test:443",
            "https://example.test:443/voice",
            "wss://example.test:443/relay",
        ),
        ("https://127.0.0.1:8443", "https://127.0.0.1:8443/voice", "wss://127.0.0.1:8443/relay"),
        ("https://[::1]:8443", "https://[::1]:8443/voice", "wss://[::1]:8443/relay"),
        ("https://localhost", "https://localhost/voice", "wss://localhost/relay"),
        ("https://1a.example.test", "https://1a.example.test/voice", "wss://1a.example.test/relay"),
        (
            "https://a-1.example.test/v1/edge~x;y%2F",
            "https://a-1.example.test/v1/edge~x;y%2F/voice",
            "wss://a-1.example.test/v1/edge~x;y%2F/relay",
        ),
    ],
)
def test_signed_addresses_keep_a_port_and_a_path_prefix(public_url, voice_url, relay_url):
    config = load_config(_env(PHONE_QUOTE_PUBLIC_URL=public_url))
    assert (config.voice_url, config.relay_url) == (voice_url, relay_url)


@pytest.mark.parametrize(
    "token",
    [None, "", " ", f" {TOKEN}", f"{TOKEN}\n", f"{TOKEN}\t"],
    ids=["missing", "empty", "space", "leading-space", "trailing-newline", "trailing-tab"],
)
def test_no_usable_auth_token_refuses_to_start(token):
    with pytest.raises(ConfigError, match="TWILIO_AUTH_TOKEN") as raised:
        load_config(_env(TWILIO_AUTH_TOKEN=token))
    assert TOKEN not in str(raised.value)


@pytest.mark.parametrize(
    "public_url",
    [
        None,
        "",
        "http://quote.example.test",
        "wss://quote.example.test",
        "https://",
        "https:///voice",
        "quote.example.test",
        "https://quote.example.test/",
        "https://quote.example.test/edge/",
        "https://quote.example.test?",
        "https://quote.example.test#",
        "https://quote.example.test?x=1",
        "https://quote.example.test#top",
        "https://user:pass@quote.example.test",
        "https://user@quote.example.test",
        "https://:pass@quote.example.test",
        " https://quote.example.test",
        "https://quote.example.test ",
        "https://quote.exam\tple.test",
        "https://quote.example.test/ed\nge",
        "https://quote.example.test/\x00",
        # Review R1 at a50e542: each was accepted and could never be signed.
        "HTTPS://example.test",
        "https://example.test:abc",
        "https://example.test:99999",
        "https://example.test;x",
        "https://example.test/a/../voice",
        # The same rule, other cases.
        "Https://example.test",
        "https://Example.test",
        "https://example.test.",
        "https://-a.example.test",
        "https://a-.example.test",
        "https://a_b.example.test",
        "https://ex%61mple.test",
        "https://" + "a" * 64 + ".test",
        "https://127.000.0.1",
        "https://0x7f.1",
        "https://1.2.3",
        "https://example.0x1f",
        "https://2130706433",
        "https://[0:0::1]",
        "https://example.test:0",
        "https://example.test:0443",
        "https://example.test:",
        "https://example.test/./voice",
        "https://example.test/a/..",
        "https://example.test/a/.",
        "https://example.test/caf\u00e9",
        "https://example.test/a b",
        "https://example.test/50%",
        "https://example.test/%zz",
        "https://example.test/a\\b",
        # Review R3 at cc2a2c5: escaped braces decode to a router parameter.
        "https://example.test/a%7Bx%7D",
        "https://example.test/a%7bx%7d",
        "https://example.test/%7Btenant:int%7D",
        "https://example.test/%7Bx:nope%7D",
        "https://example.test/a%7B",
        "https://example.test/a%7D",
    ],
)
def test_a_public_url_with_more_than_one_spelling_refuses_to_start(public_url):
    with pytest.raises(ConfigError, match="PHONE_QUOTE_PUBLIC_URL"):
        load_config(_env(PHONE_QUOTE_PUBLIC_URL=public_url))


@pytest.mark.parametrize(("raw", "port"), [("0", 0), ("80", 80), ("8080", 8080), ("65535", 65535)])
def test_a_listen_port_in_range_is_used(raw, port):
    assert load_config(_env(PHONE_QUOTE_LISTEN_PORT=raw)).listen_port == port


@pytest.mark.parametrize("raw", ["65536", "-1", "80.0", " 80", "eighty", "٨٠"])
def test_a_listen_port_out_of_range_or_not_a_number_refuses_to_start(raw):
    with pytest.raises(ConfigError, match="PHONE_QUOTE_LISTEN_PORT"):
        load_config(_env(PHONE_QUOTE_LISTEN_PORT=raw))


def test_a_listen_host_is_used_when_set():
    assert load_config(_env(PHONE_QUOTE_LISTEN_HOST="0.0.0.0")).listen_host == "0.0.0.0"


@pytest.mark.parametrize(
    ("public_url", "paths"),
    [
        ("https://example.test", ["/voice"]),
        ("https://example.test:8443", ["/voice"]),
        ("https://example.test/edge", ["/edge/voice", "/voice"]),
        ("https://example.test/v1/edge~x;y%2F", ["/v1/edge~x;y//voice", "/voice"]),
        ("https://example.test/a%20b", ["/a b/voice", "/voice"]),
        ("https://example.test/a%41b", ["/aAb/voice", "/voice"]),
    ],
)
def test_route_paths_are_decoded_and_signed_addresses_are_not(public_url, paths):
    config = load_config(_env(PHONE_QUOTE_PUBLIC_URL=public_url))
    assert config.route_paths("/voice") == paths
    assert config.voice_url == public_url + "/voice"


def test_the_token_is_not_in_the_config_repr():
    assert TOKEN not in repr(load_config(GOOD))
