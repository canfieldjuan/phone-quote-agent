# Conversation Relay traces (build sheet slice 3)

Redacted traces of two real test calls, recorded with `tools/cr_trace` run
from `main` at `8ee6e956febcf94be20abbb0a925d5a493faf25a`. The raw files stay
outside this repository. These files are evidence for the contract amendment
that follows; they do not change the contract by themselves.

The replies heard on the calls are the trace tool's fixed text. The prices in
them are placeholders, not a price list.

## Runs

| File | Raw file (name only) | `<ConversationRelay>` attributes set by the tool |
|---|---|---|
| `run1-20261210T031639Z-report-input-any.jsonl` | `raw-trace-20261210T031639Z-1634949.jsonl` | `welcomeGreeting`, `language="en-US"`, `partialPrompts="true"`, `includeInPrompt="turn-state"`, `dtmfDetection="true"`, `events="speaker-events tokens-played config-updated"`, `reportInputDuringAgentSpeech="any"` |
| `run2-20261210T032132Z-twilio-default.jsonl` | `raw-trace-20261210T032132Z-1643171.jsonl` | The same, without `reportInputDuringAgentSpeech` (Twilio's default applies) |
| `run3-20261210T034432Z-ignore-backchannel.jsonl` | `raw-trace-20261210T034432Z-1745761.jsonl` | As run 2, plus `ignoreBackchannel="true"` |

The exact attribute values are in each file's first record (`run_start`).
Every attribute not listed there was left at Twilio's default.

Both files were redacted again, from the same two raw files, after the
redactor learned to keep the session settings Twilio reports in its
`configUpdated` message. Only the `configUpdated` records changed: three
records across the two files. The recording itself is unchanged and still
comes from the tool at the commit named above.

Run 3 was recorded with the same tool code, run from `main` at
`2d660addb4117f78d45d0a658ffc8fea84ca11e9`, and redacted with the redactor at
that commit. That commit changed the redactor only, not the recording server.

## Notes for the reader

- Run 3 holds two calls with `ignoreBackchannel="true"`. Neither follows the
  call script closely. In the first the caller hung up; the second was also
  ended by the caller hanging up. The second call's transcript includes two
  short pieces of background speech that were not addressed to the line.

- Run 1 holds two calls. The first is short: the caller hung up after two
  utterances. The second loosely follows the call script in
  `tools/cr_trace/README.md`; step order and wording vary. Run 2 holds one
  call that loosely follows the same script.
- All HTTP requests in both files carried a valid Twilio signature.
- An earlier run, `raw-trace-20261210T030217Z-1608937.jsonl`, is not published.
  The tool had been started with a placeholder public address, so every
  request failed the signature check and no session opened. It holds only
  refused requests: Twilio's webhook attempts and two unsigned probes sent by
  the developer to test the tunnel.
- The tunnel route was open from before the discarded run until run 2 ended,
  and was then removed. The tunnel's route list was recorded before and after;
  the two lists hold the same routes.
