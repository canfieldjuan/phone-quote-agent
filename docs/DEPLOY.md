# Deployment

The server runs on Render (contract decision D5) as one web service. Contract
section 8 sets the shape: one server process, deployed as exactly one instance
with no autoscaling, because the call registry, the duplicate-`callSid` rule
and the admission count live in that process's memory.

## The service

Made with the Render CLI. Every value here is either public or not secret; the
secrets are set separately, below.

```bash
render services create \
  --name phone-quote-agent --type web_service --runtime python \
  --repo <this repository's GitHub URL> --branch main \
  --plan starter --region virginia --num-instances 1 --auto-deploy=false \
  --build-command "uv sync --locked --no-default-groups" \
  --start-command ".venv/bin/python -m phone_quote_agent" \
  --env-var PYTHON_VERSION=3.13.18 --env-var UV_VERSION=0.10.10 \
  --env-var PHONE_QUOTE_LISTEN_HOST=0.0.0.0 --env-var PHONE_QUOTE_LISTEN_PORT=10000 \
  --env-var PHONE_QUOTE_MENU_PATH=config/menu.json \
  --env-var PHONE_QUOTE_REPLY_DEADLINE_SECONDS=4 \
  --confirm -o json
```

Why each setting:

- **Starter plan.** A free web service sleeps after 15 minutes with no
  traffic and takes about a minute to wake, which is longer than Twilio waits
  for the voice webhook. The first call after a quiet spell would fail.
- **One instance, no autoscaling.** Section 8. The Starter plan has no
  autoscaling, and preview environments are off, so nothing starts a second
  instance.
- **Automatic deploys off.** A deploy replaces the process, and section 8
  says a restart drops every live call. While Render swaps processes, both
  run for a moment, and a call's webhook and its socket could reach different
  ones. So deploys are made by hand, when no call is live:
  `render deploys create <service id>`.
- **Build from the lock file.** `uv sync --locked` installs exactly what
  `uv.lock` names, the versions CI tests, and fails if the lock is stale.
  `--no-default-groups` leaves out the test tools and the trace server.
- **Python 3.13.18.** The version CI's 3.13 job ran on `main`. Render needs a
  full version here.
- **Listen on 0.0.0.0, port 10000.** Render's default port. The server's own
  default, 127.0.0.1, is unreachable from Render's proxy.
- **Region Virginia.** US East.

## Set by the operator, in the dashboard

These go in the service's Environment page on the Render dashboard, typed by
the operator. They are never in this repository, a command line, or a log.

| Variable | Value |
|---|---|
| `TWILIO_AUTH_TOKEN` | The Twilio account's auth token (secret) |
| `ANTHROPIC_API_KEY` | The model API key (secret) |
| `PHONE_QUOTE_PUBLIC_URL` | The service's address, `https://phone-quote-agent.onrender.com` (not secret) |

The address is known only once the service exists, and the CLI cannot change
a service's variables after that, so it is set here with the two secrets.

Until they are set, the process refuses to start (contract section 7). The
first deploy showed it: the build succeeded, then the log read
`phone-quote-agent: not starting: TWILIO_AUTH_TOKEN is not set` and the process
exited with status 2.

## Pointing the number at it

In the Twilio console, the phone number's voice configuration: "A call comes
in" goes to a webhook at `PHONE_QUOTE_PUBLIC_URL` + `/voice`, HTTP POST. The
relay socket's address comes from the same variable, so nothing else changes.
