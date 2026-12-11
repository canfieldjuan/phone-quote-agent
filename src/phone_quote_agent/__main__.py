"""Start the server: `python -m phone_quote_agent`.

The configuration is read before anything listens. When it is refused (no
Twilio auth token, contract section 7), the process exits with status 2.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping

import uvicorn

from phone_quote_agent.config import ConfigError, load_config
from phone_quote_agent.web import create_app

EXIT_BAD_CONFIG = 2


def main(env: Mapping[str, str] = os.environ) -> int:
    try:
        config = load_config(env)
    except ConfigError as exc:
        print(f"phone-quote-agent: not starting: {exc}", file=sys.stderr)
        return EXIT_BAD_CONFIG
    uvicorn.run(create_app(config), host=config.listen_host, port=config.listen_port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
