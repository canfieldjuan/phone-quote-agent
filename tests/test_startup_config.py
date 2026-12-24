"""Configuration read at startup. Contract section 7: no Twilio auth token or
model API key, no start; no start with a model the adapter has no request
settings for; the reply deadline has no default in code. D1: the models when
not set. The public address is the one every signed address is built from."""

from pathlib import Path

import pytest

from phone_quote_agent.config import (
    DEFAULT_LISTEN_HOST,
    DEFAULT_LISTEN_PORT,
    ConfigError,
    ModelConfig,
    load_config,
)
from phone_quote_agent.session import Timing

TOKEN = "test-auth-token-not-a-real-secret"
MODEL_KEY = "sk-ant-test-model-key-not-a-real-secret"
GOOD = {
    "TWILIO_AUTH_TOKEN": TOKEN,
    "ANTHROPIC_API_KEY": MODEL_KEY,
    "PHONE_QUOTE_PUBLIC_URL": "https://quote.example.test",
    "PHONE_QUOTE_MENU_PATH": "config/menu.json",
    "PHONE_QUOTE_REPLY_DEADLINE_SECONDS": "4",
}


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
    assert config.menu_path == Path("config/menu.json")
    # The watchdog defaults are the contract's 6.2a numbers: 5 s plus 100 ms a character.
    assert config.timing == Timing(
        reply_deadline_seconds=4.0, watchdog_base_seconds=5.0, watchdog_seconds_per_character=0.1
    )
    # D1: Haiku 5.5 first and Sonnet 5.5 as the fallback when neither is set.
    assert config.model == ModelConfig(MODEL_KEY, "claude-haiku-5-5", "claude-sonnet-5-5")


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


@pytest.mark.parametrize(
    "key",
    [None, "", " ", f" {MODEL_KEY}", f"{MODEL_KEY}\n", f"{MODEL_KEY}\t"],
    ids=["missing", "empty", "space", "leading-space", "trailing-newline", "trailing-tab"],
)
def test_no_usable_model_key_refuses_to_start(key):
    with pytest.raises(ConfigError, match="ANTHROPIC_API_KEY") as raised:
        load_config(_env(ANTHROPIC_API_KEY=key))
    assert MODEL_KEY not in str(raised.value)


def test_another_credential_in_the_environment_is_not_the_model_key():
    """The startup check and the requests read the same key: a token under
    another name does not stand in for it."""
    with pytest.raises(ConfigError, match="ANTHROPIC_API_KEY"):
        load_config(_env(ANTHROPIC_API_KEY=None, ANTHROPIC_AUTH_TOKEN=MODEL_KEY))


def test_the_model_key_is_not_in_the_config_repr():
    assert MODEL_KEY not in repr(load_config(GOOD))


@pytest.mark.parametrize(
    ("changes", "primary", "fallback"),
    [
        ({"PHONE_QUOTE_PRIMARY_MODEL": ""}, "claude-haiku-5-5", "claude-sonnet-5-5"),
        (
            {"PHONE_QUOTE_PRIMARY_MODEL": "claude-sonnet-5-5"},
            "claude-sonnet-5-5",
            "claude-sonnet-5-5",
        ),
        (
            {
                "PHONE_QUOTE_PRIMARY_MODEL": "claude-sonnet-5-5",
                "PHONE_QUOTE_FALLBACK_MODEL": "claude-haiku-5-5",
            },
            "claude-sonnet-5-5",
            "claude-haiku-5-5",
        ),
    ],
    ids=["empty-is-unset", "primary-set", "both-set"],
)
def test_configured_models_are_used(changes, primary, fallback):
    model = load_config(_env(**changes)).model
    assert (model.primary, model.fallback) == (primary, fallback)


@pytest.mark.parametrize("name", ["PHONE_QUOTE_PRIMARY_MODEL", "PHONE_QUOTE_FALLBACK_MODEL"])
@pytest.mark.parametrize(
    "value", ["claude-opus-5-5", "claude-haiku-4-5", "claude-haiku", "Claude-Haiku-5-5", " "]
)
def test_a_model_the_adapter_has_no_settings_for_refuses_to_start(name, value):
    with pytest.raises(ConfigError, match=name) as raised:
        load_config(_env(**{name: value}))
    # Section 11: the message is fixed text, the same whatever value was
    # configured, so it never repeats one. It names the supported models.
    assert str(raised.value) == (
        f"{name} must be a model the adapter supports: claude-haiku-5-5, claude-sonnet-5-5"
    )


@pytest.mark.parametrize("menu_path", [None, ""])
def test_no_menu_path_refuses_to_start(menu_path):
    with pytest.raises(ConfigError, match="PHONE_QUOTE_MENU_PATH"):
        load_config(_env(PHONE_QUOTE_MENU_PATH=menu_path))


@pytest.mark.parametrize(
    ("changes", "timing"),
    [
        ({"PHONE_QUOTE_REPLY_DEADLINE_SECONDS": "0.5"}, Timing(0.5, 5.0, 0.1)),
        ({"PHONE_QUOTE_REPLY_DEADLINE_SECONDS": "4.0"}, Timing(4.0, 5.0, 0.1)),
        ({"PHONE_QUOTE_REPLY_DEADLINE_SECONDS": "0.0001"}, Timing(0.0001, 5.0, 0.1)),
        ({"PHONE_QUOTE_WATCHDOG_BASE_SECONDS": "7"}, Timing(4.0, 7.0, 0.1)),
        ({"PHONE_QUOTE_WATCHDOG_BASE_SECONDS": ""}, Timing(4.0, 5.0, 0.1)),
        ({"PHONE_QUOTE_WATCHDOG_SECONDS_PER_CHARACTER": "0.05"}, Timing(4.0, 5.0, 0.05)),
        ({"PHONE_QUOTE_WATCHDOG_SECONDS_PER_CHARACTER": "0"}, Timing(4.0, 5.0, 0.0)),
        ({"PHONE_QUOTE_WATCHDOG_SECONDS_PER_CHARACTER": ""}, Timing(4.0, 5.0, 0.1)),
    ],
)
def test_timing_settings_are_used(changes, timing):
    assert load_config(_env(**changes)).timing == timing


BAD_SECONDS = [
    "0",
    "0.0",
    "-1",
    "+4",
    "4.",
    ".5",
    "1e3",
    "inf",
    "nan",
    " 4",
    "4 ",
    "4_0",
    "٤",
    "4s",
    "x",
    "9" * 400,  # plain digits that float() turns into inf
]


@pytest.mark.parametrize("raw", [None, "", *BAD_SECONDS])
def test_a_reply_deadline_that_is_missing_or_not_positive_seconds_refuses_to_start(raw):
    name = "PHONE_QUOTE_REPLY_DEADLINE_SECONDS"
    with pytest.raises(ConfigError) as raised:
        load_config(_env(**{name: raw}))
    # One of the fixed messages, so the configured value is never repeated (11).
    assert str(raised.value) in {
        f"{name} is not set",
        f"{name} must be a number of seconds, such as 4 or 0.5",
        f"{name} must be more than 0",
        f"{name} is too large",
    }


def test_large_but_finite_seconds_are_used():
    # Only a value that overflows is refused; no upper bound is set.
    big = "9" * 300
    timing = load_config(_env(PHONE_QUOTE_REPLY_DEADLINE_SECONDS=big)).timing
    assert timing.reply_deadline_seconds == float(big)


@pytest.mark.parametrize("raw", BAD_SECONDS)
def test_a_watchdog_base_that_is_not_positive_seconds_refuses_to_start(raw):
    with pytest.raises(ConfigError, match="PHONE_QUOTE_WATCHDOG_BASE_SECONDS"):
        load_config(_env(PHONE_QUOTE_WATCHDOG_BASE_SECONDS=raw))


@pytest.mark.parametrize("raw", [r for r in BAD_SECONDS if r not in ("0", "0.0")])
def test_a_watchdog_rate_that_is_not_seconds_refuses_to_start(raw):
    with pytest.raises(ConfigError, match="PHONE_QUOTE_WATCHDOG_SECONDS_PER_CHARACTER"):
        load_config(_env(PHONE_QUOTE_WATCHDOG_SECONDS_PER_CHARACTER=raw))


# --- the speech debug setting (section 11, section 12 item 30 (d)) --------------------


@pytest.mark.parametrize(
    ("value", "setting"),
    [(None, False), ("", False), ("0", False), ("1", True)],
    ids=["unset", "empty", "zero", "one"],
)
def test_the_speech_debug_setting_is_on_only_for_one(value, setting):
    assert load_config(_env(PHONE_QUOTE_DEBUG_SPEECH=value)).debug_speech is setting


@pytest.mark.parametrize(
    "value",
    ["true", "on", "yes", "2", "11", " 1", "1 ", "00", "01", "-1", "1\n", "１", "False", "off"],
)
def test_any_other_speech_debug_value_refuses_to_start(value):
    with pytest.raises(ConfigError) as refused:
        load_config(_env(PHONE_QUOTE_DEBUG_SPEECH=value))
    # The same text whatever the value, so the error repeats none of it.
    assert str(refused.value) == "PHONE_QUOTE_DEBUG_SPEECH must be 1, 0 or empty"
