import pytest

from cr_trace.app import create_app
from cr_trace.config import TraceConfig, load_config
from cr_trace.recorder import Recorder

AUTH_TOKEN = "test-auth-token-not-a-real-one"
PUBLIC_URL = "https://trace-host.example/cr-trace"


@pytest.fixture
def env(tmp_path):
    return {
        "TWILIO_AUTH_TOKEN": AUTH_TOKEN,
        "CR_TRACE_PUBLIC_URL": PUBLIC_URL,
        "CR_TRACE_DIR": str(tmp_path),
    }


@pytest.fixture
def config(env, tmp_path_factory) -> TraceConfig:
    # A repo root that is certainly not an ancestor of the trace directory.
    return load_config(env, repo_root=tmp_path_factory.mktemp("repo"))


@pytest.fixture
def recorder(config):
    rec = Recorder(config.trace_dir)
    yield rec
    rec.close()


@pytest.fixture
def app(config, recorder):
    return create_app(config, recorder)
