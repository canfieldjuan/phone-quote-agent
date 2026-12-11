"""Start the server: `python -m phone_quote_agent`.

The configuration and the menu are read before anything listens. When either
is refused (no Twilio auth token, model API key or reply deadline, or a model
the adapter does not support, contract section 7; an invalid menu, section 3),
the process exits with status 2.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping

import uvicorn

from phone_quote_agent.config import ConfigError, load_config
from phone_quote_agent.menu import MenuError, load_menu
from phone_quote_agent.model_adapter import ClaudeModel, create_client
from phone_quote_agent.model_view import menu_view
from phone_quote_agent.web import create_app

EXIT_BAD_CONFIG = 2


def main(env: Mapping[str, str] = os.environ) -> int:
    try:
        config = load_config(env)
        menu = load_menu(config.menu_path)
    except (ConfigError, MenuError) as exc:
        print(f"phone-quote-agent: not starting: {exc}", file=sys.stderr)
        return EXIT_BAD_CONFIG
    # The key the configuration read is the one credential the client sends.
    client = create_client(config.model.api_key, config.timing.reply_deadline_seconds)
    model = ClaudeModel(client, menu_view(menu), config.model.primary, config.model.fallback)
    app = create_app(config, menu, model)
    uvicorn.run(app, host=config.listen_host, port=config.listen_port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
