# model_runs: measure the models on the production request path

Not product code. It answers two things slice 7 needs live requests for:

- **Decision D1:** the time from sending a request to the whole result, for both
  models, compared with the 4-second reply deadline. Each model is measured
  with its production settings and, for comparison, with one other pair of
  settings: thinking off at medium effort for the primary model, and adaptive
  thinking at low effort for the fallback.
- **Build sheet row 7:** real model outputs, recorded for the adapter tests.

It also shows whether the API accepts a history with a `confirm` call recorded
with no version (input `{}`), and how long the first request takes, which
includes compiling the strict tool schemas.

## What it sends

- **The requests:** every call situation in `SCENARIOS` (`__main__.py`),
  each built by driving a real call session, is sent to both models, five
  times with the production settings and twice with the comparison
  settings. That is 14 requests a situation.
- **The path:** every request goes through `ClaudeModel.answer` and
  `create_client`, as the server sends them.

## The limits, enforced in code

`guard.py` is the only transport the client has. It enforces these limits:

- **One endpoint:** it sends nothing but `POST https://api.anthropic.com/v1/messages`.
- **The request cap:** it stops at `MAX_REQUESTS` requests.
- **The spend cap:** it stops before a request that could take the estimated
  spend past `MAX_DOLLARS`, $1.00.
  - The estimate overstates the cost. Cache reads are counted at the full
    input price, and any stream that didn't finish is charged the most output
    a request can produce.
  - Prices are from the Claude API documentation.

Both caps are constants in `__main__.py`, not options.

## How it treats the key and the ids

- **The key** is read from `ANTHROPIC_API_KEY` only.
  - It's never printed or written.
  - The tool refuses to start if `ANTHROPIC_CUSTOM_HEADERS` is set, as the
    server does (contract section 7): the SDK would add its headers to every
    request. `ANTHROPIC_BASE_URL` has no effect, because the model host is
    fixed in code (contract section 11).
- **The files** keep no headers. Every value the API ties to the account or
  the request is replaced by a placeholder that copies no part of it:
  - each string under an `id`, `request_id` or `signature` key (thinking
    blocks carry signatures);
  - the `data` of a `redacted_thinking` block.
- **A final check** looks for the key, those values and every response's
  request id in all the output. If any of them is found, nothing is written.
- **Lost requests:** a request whose connection drops, before or while its
  response is read, is still counted, recorded and charged at the worst case.

## Running it

Run it in your own interactive terminal, not from Claude's chat box: the
silent prompt needs a terminal. The key is typed at that prompt, so it doesn't
land in your shell history, and it's passed to this one command only:

```bash
cd ~/Desktop/twilio-quote-agent/tools && read -rsp 'Anthropic API key: ' KEY && echo && ANTHROPIC_API_KEY="$KEY" uv run --frozen python -m model_runs ~/model-runs-out; unset KEY
```

It writes three files to the output directory, which must not already exist:

| File | What it holds |
|---|---|
| `summary.json` | Per model and arm: the warm median, p90 and maximum time; the first request's time; how many answers came within the deadline |
| `exchanges.jsonl` | One row per request: the situation, model, arm, timings, usage, estimated cost, outcome and the scrubbed response events |
| `requests.jsonl` | Each distinct request body, as sent |

It prints nothing while the requests run, which takes a few minutes. The
summary appears when it finishes.

The exit status is 0 when the whole plan ran, 1 when it stopped early or wrote
nothing, and 2 when it refused to start.

## The recorded run

The files from the latest run are committed unchanged in
`tests/recordings/model_runs`. `tests/test_model_recordings.py` replays each
recorded response through the adapter. A change to the adapter's request, the
menu, the situations or the plan makes those tests fail. To bring them up
to date, run the tool again and replace the three files in a reviewed change.
