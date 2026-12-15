# phone-quote-agent

A voice agent that gives a price quote over the phone and texts the confirmed
quote to the caller. Speech is handled by Twilio Conversation Relay; this
repository is the server behind it.

Status: in development. `docs/BUILD-SHEET.md` lists what is built.

- `docs/CONTRACT.md`: how the agent must behave.
- `docs/BUILD-SHEET.md`: what gets built, in what order.
- `docs/DEPLOY.md`: how the server is deployed.

All prices, menu items and labels in this repository are invented samples.

## Development

Requires Python 3.12 or newer and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

Configuration comes from environment variables. `config/example.env` lists
them with placeholder values. Never commit real values.

## License

MIT. See `LICENSE`.
