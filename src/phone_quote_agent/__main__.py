"""Start the server: `python -m phone_quote_agent`.

The configuration and the menu are read, and the model client built, before
anything listens. When any is refused (no Twilio auth token, model API key or
reply deadline, a model the adapter does not support, or
ANTHROPIC_CUSTOM_HEADERS set, contract section 7; an invalid menu, section 3),
the process exits with status 2. So it does when the speech debug setting
holds a value that is neither on nor off (section 11); when it is on, one
warning line says so before anything listens.
"""

from __future__ import annotations

import logging
import os
import sys
from collections.abc import Mapping

import uvicorn

from phone_quote_agent.config import ConfigError, load_config
from phone_quote_agent.menu import MenuError, load_menu
from phone_quote_agent.model_adapter import ClaudeModel, ClientEnvironmentError, create_client
from phone_quote_agent.model_view import menu_view
from phone_quote_agent.web import create_app

EXIT_BAD_CONFIG = 2

log = logging.getLogger(__name__)


def main(env: Mapping[str, str] = os.environ) -> int:
    try:
        config = load_config(env)
        menu = load_menu(config.menu_path)
        # The key the configuration read is the one credential the client sends.
        client = create_client(config.model.api_key, config.timing.reply_deadline_seconds)
    except (ConfigError, MenuError, ClientEnvironmentError) as exc:
        print(f"phone-quote-agent: not starting: {exc}", file=sys.stderr)
        return EXIT_BAD_CONFIG
    model = ClaudeModel(client, menu_view(menu), config.model.primary, config.model.fallback)
    app = create_app(config, menu, model)
    if config.debug_speech:
        log.warning(
            "speech debug logging is on: callers' words, the agent's lines and "
            "the model's reply text are written to the log"
        )
    uvicorn.run(app, host=config.listen_host, port=config.listen_port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
