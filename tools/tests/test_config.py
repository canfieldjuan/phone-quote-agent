import pytest

from cr_trace.config import DEFAULT_TWIML_ATTRIBUTES, ConfigError, load_config


def load(env, tmp_path_factory):
    return load_config(env, repo_root=tmp_path_factory.mktemp("repo"))


def test_valid_config(env, tmp_path, tmp_path_factory):
    config = load(env, tmp_path_factory)
    assert config.voice_url == "https://trace-host.example/cr-trace/voice"
    assert config.action_url == "https://trace-host.example/cr-trace/connect-action"
    assert config.websocket_url == f"wss://trace-host.example/cr-trace/ws/{config.run_token}"
    assert config.trace_dir == tmp_path
    assert config.listen_port == 8791
    assert dict(config.twiml_attributes) == dict(DEFAULT_TWIML_ATTRIBUTES)


def test_run_token_is_long_and_new_each_run(env, tmp_path_factory):
    first, second = load(env, tmp_path_factory), load(env, tmp_path_factory)
    assert first.run_token != second.run_token
    assert len(first.run_token) >= 32


def test_auth_token_is_not_in_the_repr(env, tmp_path_factory):
    config = load(env, tmp_path_factory)
    assert env["TWILIO_AUTH_TOKEN"] not in repr(config)
    assert config.run_token not in repr(config)


@pytest.mark.parametrize("missing", ["TWILIO_AUTH_TOKEN", "CR_TRACE_PUBLIC_URL", "CR_TRACE_DIR"])
def test_required_settings(env, tmp_path_factory, missing):
    del env[missing]
    with pytest.raises(ConfigError, match=missing):
        load(env, tmp_path_factory)
    env[missing] = ""
    with pytest.raises(ConfigError, match=missing):
        load(env, tmp_path_factory)


@pytest.mark.parametrize(
    "url",
    [
        "http://trace-host.example",
        "wss://trace-host.example",
        "trace-host.example",
        "https://",
        "https://trace-host.example/",
        "https://trace-host.example/cr-trace/",
        "https://trace-host.example?x=1",
        "https://trace-host.example#frag",
        "https://user:pw@trace-host.example",
    ],
)
def test_bad_public_url(env, tmp_path_factory, url):
    env["CR_TRACE_PUBLIC_URL"] = url
    with pytest.raises(ConfigError, match="CR_TRACE_PUBLIC_URL"):
        load(env, tmp_path_factory)


@pytest.mark.parametrize(
    "url",
    ["https://trace-host.example", "https://trace-host.example:8443", "https://h.example/a/b"],
)
def test_good_public_url(env, tmp_path_factory, url):
    env["CR_TRACE_PUBLIC_URL"] = url
    assert load(env, tmp_path_factory).public_url == url


def test_trace_dir_must_be_absolute_and_exist(env, tmp_path, tmp_path_factory):
    env["CR_TRACE_DIR"] = "relative/dir"
    with pytest.raises(ConfigError, match="absolute"):
        load(env, tmp_path_factory)
    env["CR_TRACE_DIR"] = str(tmp_path / "missing")
    with pytest.raises(ConfigError, match="existing directory"):
        load(env, tmp_path_factory)
    a_file = tmp_path / "file"
    a_file.write_text("x")
    env["CR_TRACE_DIR"] = str(a_file)
    with pytest.raises(ConfigError, match="existing directory"):
        load(env, tmp_path_factory)


def test_trace_dir_inside_the_repository_is_refused(env, tmp_path):
    repo = tmp_path / "repo"
    inside = repo / "docs" / "traces"
    inside.mkdir(parents=True)
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    sneaky = tmp_path / "link"
    sneaky.symlink_to(inside)

    for refused in (repo, inside, sneaky, repo / "docs" / ".." / "docs" / "traces"):
        env["CR_TRACE_DIR"] = str(refused)
        with pytest.raises(ConfigError, match="outside the repository"):
            load_config(env, repo_root=repo)

    env["CR_TRACE_DIR"] = str(outside)
    assert load_config(env, repo_root=repo).trace_dir == outside


def test_default_repo_root_is_this_repository(env):
    from cr_trace.config import REPO_ROOT

    assert (REPO_ROOT / "pyproject.toml").is_file()
    inside = REPO_ROOT / "docs"
    env["CR_TRACE_DIR"] = str(inside)
    with pytest.raises(ConfigError, match="outside the repository"):
        load_config(env)


@pytest.mark.parametrize("port", ["1024", "8791", "65535"])
def test_good_port(env, tmp_path_factory, port):
    env["CR_TRACE_LISTEN_PORT"] = port
    assert load(env, tmp_path_factory).listen_port == int(port)


@pytest.mark.parametrize("port", ["", "0", "80", "1023", "65536", "-1", "8791.0", "abc", "٨٧٩١"])
def test_bad_port(env, tmp_path_factory, port):
    env["CR_TRACE_LISTEN_PORT"] = port
    with pytest.raises(ConfigError, match="CR_TRACE_LISTEN_PORT"):
        load(env, tmp_path_factory)


def test_twiml_overrides(env, tmp_path_factory):
    env["CR_TRACE_TWIML_ATTRS"] = (
        '{"interruptible": "speech", "partialPrompts": "false", "includeInPrompt": null}'
    )
    attrs = load(env, tmp_path_factory).twiml_attributes
    assert attrs["interruptible"] == "speech"
    assert attrs["partialPrompts"] == "false"
    assert "includeInPrompt" not in attrs
    assert attrs["language"] == "en-US"


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        "[]",
        '"x"',
        '{"url": "wss://elsewhere.example/ws"}',
        '{"action": "https://elsewhere.example"}',
        '{"madeUp": "x"}',
        '{"interruptible": true}',
        '{"interruptible": 1}',
        '{"interruptible": ["speech"]}',
    ],
)
def test_bad_twiml_overrides(env, tmp_path_factory, raw):
    env["CR_TRACE_TWIML_ATTRS"] = raw
    with pytest.raises(ConfigError, match="CR_TRACE_TWIML_ATTRS"):
        load(env, tmp_path_factory)
