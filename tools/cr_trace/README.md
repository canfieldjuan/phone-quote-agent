# cr_trace: one-call Conversation Relay trace

A throwaway logging server. It is not product code. It records everything
Twilio sends during one test call so that contract sections 6.2 and 6.2a can
be confirmed or amended (contract section 12, item 12), and it records which
URL form validates the WebSocket handshake signature (item 8).

## Rules (build sheet section 8)

- It runs only for the length of a test call. The tunnel is opened before the
  call and closed after it.
- Both HTTP routes verify Twilio's signature with Twilio's own validator,
  against a URL built from `CR_TRACE_PUBLIC_URL`, never from request headers.
- The WebSocket address ends in a random token made new for each run. Any
  other token is refused before the connection is accepted.
- The raw trace holds phone numbers, ids and signatures. The tool refuses to
  write it inside this repository. Only a redacted trace is committed.
- The server listens on loopback only.
- A request body over 64 KiB is refused with 413 and only its route and
  declared length are recorded. Requests without a valid signature are
  recorded in full only while a 1 MiB budget for the run lasts; after that
  they are counted, and the count is written when the run closes. Signed
  requests and the WebSocket session are always recorded in full.

## Settings

| Variable | Meaning |
|---|---|
| `TWILIO_AUTH_TOKEN` | The account's auth token. Set it in your own shell. Required. |
| `CR_TRACE_PUBLIC_URL` | The public https address of the tunnel, with any path prefix, no trailing slash. Required. |
| `CR_TRACE_DIR` | Existing absolute directory outside this repository for the raw trace. Required. |
| `CR_TRACE_LISTEN_PORT` | Local port. Default 8791. |
| `CR_TRACE_TWIML_ATTRS` | JSON object of `<ConversationRelay>` attributes to set or, with `null`, to leave at Twilio's default. |

Defaults sent to Twilio: `partialPrompts="true"`,
`includeInPrompt="turn-state"`, `dtmfDetection="true"`,
`events="speaker-events tokens-played config-updated"`, `language="en-US"`.
Everything else is Twilio's own default unless overridden.

## Run

```bash
cd tools && uv run python -m cr_trace
```

The tool prints the raw trace path and the voice webhook URL. Point the phone
number's voice webhook (HTTP POST) at that URL, then call the number.

## What the server does on the call

- Any finished caller utterance gets a long, fixed reply of about fifteen
  seconds, shaped like a quote read-back.
- An utterance containing "short" gets the one-word reply "Okay."
- An utterance containing "goodbye" ends the session with `handoffData`, which
  makes Twilio call the `<Connect>` action URL.

## Call script

Say nothing private on the call: what is said stays in the redacted trace.

1. Wait for the greeting to finish. Say "full detail". Let the whole reply
   play. Stay silent for ten seconds. (No interrupt; speech-ended signal;
   start delay and speech rate.)
2. Say "full detail". While the reply is playing, say "wait, stop". (Interrupt
   ordering.)
3. Say "full detail", pause about one second, then say "yeah" before the reply
   starts or just as it starts. (Speech in the gap before audio.)
4. Say "full detail". While the reply is playing, say "uh huh" quietly.
   (Short backchannel.)
5. Say "a short one". After "Okay." plays, say a long sentence of your own.
   (Partial prompts.)
6. Press a keypad digit.
7. Say "goodbye". (End message and action callback.)

## Redact

```bash
cd tools && uv run python -m cr_trace.redact /path/to/raw-trace-....jsonl ../docs/traces/NAME.jsonl
```

Values are copied only for keys on an allow-list. Every other string becomes
`<redacted:LENGTH>`, so a message shape nobody has seen yet stays visible
without its contents. The redactor then searches its own output for every
sensitive value found in the raw trace and writes nothing if one is present.
Extending the allow-list is a reviewed change.

One message has a rule of its own. In an `info` message named `configUpdated`,
the settings under `value.session` that the contract pins are kept, each only
when its value is one of the values listed for it in `redact.py` (on/off
words, a small named set, or a plain number). Every other setting there, and
the same names anywhere else, stay hidden.

A request without a valid signature could have come from anyone while the
tunnel was open. For those the redacted trace keeps only the route, the
failed signature result, and how many headers and form fields there were.
