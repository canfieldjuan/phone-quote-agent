"""Run with: uv run python -m cr_trace   (from the tools/ directory)"""

import os
import sys

import uvicorn

from cr_trace.app import create_app
from cr_trace.config import ConfigError, load_config
from cr_trace.recorder import Recorder


def main() -> int:
    try:
        config = load_config(os.environ)
    except ConfigError as exc:
        print(f"cr_trace: refusing to start: {exc}", file=sys.stderr)
        return 2
    recorder = Recorder(config.trace_dir)
    print(f"cr_trace: raw trace -> {recorder.path}", flush=True)
    print(f"cr_trace: voice webhook (HTTP POST): {config.voice_url}", flush=True)
    try:
        # Loopback only: the tunnel is the one way in.
        uvicorn.run(
            create_app(config, recorder),
            host="127.0.0.1",
            port=config.listen_port,
            access_log=False,
            log_level="warning",
        )
    finally:
        recorder.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
