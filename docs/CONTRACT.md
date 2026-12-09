# Phone quote agent: behavioral contract

Status: PROPOSED. Not accepted. No implementation exists.
Accepting this contract is the operator's decision. Implementation starts only
after that acceptance. If implementation reveals a missing decision, this file
is amended and recommitted before the behavior is coded.

## 1. Purpose and scope

A caller dials a Twilio phone number and gets a price quote for mobile auto
detailing by talking to a voice agent. The caller can change any answer at any
time. After the caller confirms the quote, they receive it by text message.

Built for the Twilio Voice AI Hackathon, Track 1. Speech-to-text and
text-to-speech are done by Twilio Conversation Relay. This contract covers the
server behind it.

In scope (V1): one inbound call, one vehicle, one quote, an SMS of the
confirmed quote, hand-off to a person.

Out of scope (V1): booking, payment, calendars, outbound calls, more than one
vehicle per call, languages other than English, storing customer records.

## 2. Parts and who owns what

| Part | Owns | Must never |
|---|---|---|
| Twilio Conversation Relay | Audio, speech-to-text, text-to-speech, interruption detection | n/a (external) |
| Call session (our code) | All per-call state, every decision that changes the quote, everything spoken about money | Accept a value it has not validated |
| Quote form (our code) | The selection: vehicle class, package, add-ons, and its version number | Hold a value outside the menu |
| Price calculator (our code) | The price | Read anything except a selection and the price table |
| Model adapter | Turning caller speech into proposals and conversational replies | Set, compute, or speak a price; change state directly |
| SMS sender (our code) | Sending the confirmed quote | Send anything not built from a confirmed snapshot |

The model is replaceable. Nothing in this contract depends on which model is
used. The model adapter has exactly one input (the conversation so far, with
money redacted as in 6.3) and one output (zero or more proposals plus reply
text).

## 3. The menu and the price table

The menu is a closed configuration file loaded and validated once at startup.
It is immutable while the process runs. A process with an invalid menu refuses
to start.

Shape:

- `vehicle_classes`: closed list of ids. Sample: `sedan`, `suv`, `truck`, `van`.
- `packages`: closed list of ids. Sample: `exterior`, `interior`, `full`.
- `add_ons`: closed list of ids. Sample: `pet_hair`, `engine_bay`,
  `headlight_restoration`, `clay_wax`, `odor_treatment`.
- `base_price_cents[vehicle_class][package]`: one positive integer for every
  pair. A missing pair is a startup failure.
- `add_on_price_cents[add_on][vehicle_class]`: one positive integer for every
  pair. A missing pair is a startup failure.
- `menu_version`: a hash of the canonical file contents.

All ids and prices in this repository are invented samples. They are not any
real business's rates.

Validation at startup: ids are unique and match `^[a-z][a-z0-9_]{0,31}$`; every
price is an integer in `1..10_000_000`; no extra keys; both price maps are
total over their id lists.

## 4. Quote form

A selection is `{vehicle_class, package, add_ons}` where `vehicle_class` and
`package` are each one menu id or unset, and `add_ons` is a set of menu ids
(possibly empty).

- A selection is **complete** when `vehicle_class` and `package` are both set.
- Every accepted change increments `version` by exactly 1. `version` starts
  at 0 and never decreases within a call.
- The only operations are: `set_vehicle_class(id)`, `set_package(id)`,
  `add_add_on(id)`, `remove_add_on(id)`.
- An operation naming an id not in the menu is rejected. A rejected operation
  changes nothing, including `version`.
- An operation that leaves the selection unchanged (setting the same value,
  adding a present add-on, removing an absent one) is accepted as a no-op and
  does not increment `version`.

## 5. Price calculator

`price(selection, menu) -> {lines, total_cents}` is a pure function.

- Defined only for a complete selection. Calling it on an incomplete selection
  is an error, never a partial price.
- `lines` is: one line for the package at
  `base_price_cents[vehicle_class][package]`, then one line per selected
  add-on at `add_on_price_cents[add_on][vehicle_class]`, in menu order.
- `total_cents` is the integer sum of the lines. No floats, no rounding, no
  tax, no discounts.
- The price is always recomputed from the whole selection. No running total is
  ever adjusted.

## 6. Call behavior

### 6.1 States

| State | Meaning |
|---|---|
| `COLLECTING` | Selection incomplete, or complete but not yet read back |
| `READ_BACK(v)` | The quote for version `v` has been spoken to the end |
| `CONFIRMED(v)` | The caller confirmed version `v` after hearing it |
| `HANDOFF` | The call is being passed to a person |
| `ENDED` | Terminal |

### 6.2 Transitions

1. An accepted change that increments `version` moves the call to
   `COLLECTING` from any of `COLLECTING`, `READ_BACK`, `CONFIRMED`. This is
   the rule that cancels a confirmation.
2. When the selection is complete and the state is `COLLECTING`, the call
   session speaks the read-back for the current version (6.3).
3. The state becomes `READ_BACK(v)` only when the read-back for `v` was
   delivered without a Conversation Relay `interrupt` message arriving before
   its end. An interrupted read-back leaves the state `COLLECTING`, and the
   read-back is spoken again after the caller's interruption is handled.
4. A confirmation is accepted only when the state is `READ_BACK(v)`, the
   confirmation names version `v`, and `v` equals the current `version`. Any
   other confirmation is rejected and changes nothing.
5. On `CONFIRMED(v)` the call session takes an immutable **snapshot**:
   `{call_sid, version, selection, lines, total_cents, menu_version}`.
6. A hand-off request moves any non-terminal state to `HANDOFF`.
7. A caller hang-up or a closed connection moves any state to `ENDED`.

### 6.3 Who speaks about money

- Every utterance that contains a price is produced by the call session from a
  fixed template filled with calculator output. This covers the read-back and
  answers to "how much is X".
- The model is never given a price. The menu it sees contains ids and
  descriptions only. Tool results and the conversation history it receives
  replace every spoken amount with a placeholder such as
  `[quote v3 read to caller]`.
- To answer a price question the model emits a `say_price(item)` proposal; the
  call session validates `item` against the menu and speaks the templated
  answer. A price for an add-on or package needs a known `vehicle_class`; if
  it is unset the call session asks for the vehicle instead.
- Backstop: model-authored reply text is checked sentence by sentence before
  it is sent to Twilio. A sentence containing a digit, a currency symbol, or
  the words `dollar`, `dollars`, `buck`, `bucks`, `cent`, `cents` is not
  spoken; the call session speaks a fixed neutral line instead and logs the
  event. This check is lexical and does not catch spelled-out numbers. It is a
  backstop only. The enforcing mechanism is that the model has no prices.

### 6.4 What the model can propose

A closed set, each with a strict schema whose id fields are enums generated
from the menu:

- `set_vehicle_class`, `set_package`, `add_add_on`, `remove_add_on`
- `say_price(item)`
- `confirm(version)`
- `request_handoff(reason)` with `reason` in `off_menu`, `caller_asked`,
  `cannot_understand`

The call session validates every proposal again against the menu and the
state, whatever the schema guaranteed. A proposal that fails validation is
rejected, the rejection is returned to the model as a tool error, and nothing
else changes. Proposals from one model response are applied in order; a
rejected one does not stop later ones.

### 6.5 SMS

- Text is built only from a snapshot. It lists each line and the total, and
  states that this is an estimate for the vehicle described.
- Recipient is the caller's own number from Twilio's `setup` message. A number
  spoken during the call is never used.
- The caller is asked for permission before a text is sent. No permission, no
  text.
- At most one SMS per `(call_sid, version)`. A resend attempt for the same
  pair is a no-op.
- At most 3 SMS per call. If a caller confirms a later version, the new text
  says it replaces the earlier one.
- If the caller's number is withheld or not a valid E.164 number, no SMS is
  attempted and the agent says so.
- If Twilio rejects the send, the agent tells the caller the text failed. No
  automatic retry.

### 6.6 Hand-off

- The call session sends Conversation Relay an `end` message with
  `handoffData` carrying the reason code. The `<Connect>` action handler
  returns TwiML that dials the configured owner number.
- If no owner number is configured, or the dial is not answered, the caller
  hears a fixed message that someone will call back, and the call ends.
- Requests outside the menu (a boat, an RV, a second vehicle, a discount) are
  hand-off cases. The agent never improvises a price for them.

## 7. Failure cases

| Case | Required behavior |
|---|---|
| HTTP webhook with a missing or invalid `X-Twilio-Signature` | `403`, nothing processed |
| WebSocket handshake with a missing or invalid `X-Twilio-Signature` | Handshake refused |
| Twilio auth token not configured | Process refuses to start |
| Model proposes an id outside the menu | Rejected (4, 6.4); state unchanged |
| Model confirms a stale or never-read version | Rejected (6.2 rule 4) |
| Model returns no usable output, errors, refuses, or exceeds the reply deadline | Caller hears a fixed "one moment" line once; the turn is retried once; a second failure triggers hand-off with reason `cannot_understand` |
| Caller interrupts the agent | Current speech stops; any in-flight model request for the older turn is abandoned and its proposals are discarded (8) |
| Caller is silent after the agent finishes | One re-prompt after 8 seconds; after a further 8 seconds a goodbye line and the call ends |
| Connection closes or caller hangs up before confirmation | No SMS. Call state is discarded |
| Connection closes after confirmation but before the SMS is sent | The SMS is still sent once from the snapshot, if permission was given |
| Conversation Relay `error` message | Logged with its description; the call continues unless Twilio ends it |
| Malformed or unknown message from Twilio | Ignored and logged; state unchanged |
| Call exceeds 10 minutes | Goodbye line and the call ends |
| More than the configured number of concurrent calls | New call hears a fixed busy line and ends |

## 8. Concurrency model

- State is per call, keyed by `callSid`, held in memory. Calls share nothing
  mutable. The menu is shared and immutable.
- Each call has one event queue and one consumer. Twilio messages, model
  results, and timers are all events on that queue. State is changed only by
  that consumer, one event at a time.
- Every caller turn has a turn number. A model result carries the turn number
  it was requested for. A result whose turn number is not the current one is
  discarded whole: no proposals applied, no text spoken.
- A `prompt` with `last: true` or an `interrupt` advances the turn number.
- SMS sending is keyed by `(call_sid, version)` and checked-and-recorded by
  the call's single consumer before the send, so two events cannot both send.
- State for a call is removed when the call reaches `ENDED` and any pending
  SMS for its snapshot has completed or failed.
- A process restart drops all live calls. That is accepted for V1.

## 9. Invariants

I1. Every amount spoken or texted equals calculator output for a selection
    that existed in this call under the loaded menu.
I2. No state field holds an id outside the menu.
I3. A snapshot exists only for a version that was read back in full and then
    confirmed while still current.
I4. An SMS body is a function of one snapshot and nothing else.
I5. At most one SMS per `(call_sid, version)`; at most 3 per call; recipient
    is always the caller's own number.
I6. `version` increases by exactly 1 on each effective change and never
    otherwise.
I7. A model result for an older turn has no effect.
I8. No unsigned request changes state or receives call data.
I9. The model's input never contains a price.

## 10. Restrictions and why they exist

| Restriction | What it costs | Need it serves |
|---|---|---|
| Answers only from the menu | Unusual vehicles go to a person | I1, I2: a price must exist for every accepted selection |
| One vehicle per call | Two-car households need a person or a second call | V1 scope; a multi-vehicle form is additive later |
| SMS only to the caller's number, with permission | No "text my spouse" | Stops the public demo line being used to text arbitrary numbers |
| 3 SMS per call | A fourth confirmed change is not texted | Bounds cost per call on a public number |
| 10-minute call cap, concurrency cap | Rare long calls are cut off | Bounds Twilio and model spend through the judging window |
| Model never sees prices | Price answers are templated, less conversational | I1, I9 |
| English only | Other languages go to a person | V1 scope |

## 11. Privacy and the public repository

- Logs carry `callSid`, event types, proposal outcomes, versions, and timings.
  Phone numbers are logged as last four digits only.
- Caller speech and agent speech are logged only when an explicit debug
  setting is on. It is off by default.
- Nothing is persisted after a call beyond logs.
- No credentials, real phone numbers, or real prices are committed. Secrets
  come from the environment.

## 12. Settling evidence

The contract is met when all of the following exist and pass.

1. **Menu validation**: tests for each startup rule in 3, each with a failing
   and a passing case.
2. **Calculator**: every `vehicle_class x package x add-on subset` of the
   sample menu compared against an independently written sum; incomplete
   selections raise.
3. **Quote form**: each operation with a menu id, a non-menu id, and a no-op;
   `version` checked after each (I2, I6).
4. **State machine**: a replay harness that feeds scripted Conversation Relay
   messages and scripted model outputs, with no network. Required scripts:
   happy path; change after read-back; change after confirmation (confirmation
   cancelled, new read-back required); interrupted read-back then "yes"
   (rejected); confirm with stale version (rejected); confirm before any
   read-back (rejected).
5. **Money channel**: scripted model text containing each backstop trigger is
   not forwarded; a test asserts the model adapter's input for a full call
   contains no amount from the menu (I9).
6. **Concurrency**: a late model result for an older turn is discarded (I7);
   two confirmation events for one version produce one SMS (I5).
7. **SMS**: body equals the template applied to the snapshot (I4); withheld
   number, no permission, fourth SMS, and Twilio send failure each behave as
   in 6.5.
8. **Signatures**: valid, missing, wrong, and tampered-body cases on every
   HTTP route and on the WebSocket handshake (I8); missing auth token refuses
   to start.
9. **Every row of section 7** has at least one test that fails when the
   behavior is removed.
10. **Mutation check**: for each invariant I1 to I9, removing the enforcing
    code makes at least one test fail. Survivors are explained or fixed.
11. **Live proof**: one recorded real call on a real Twilio number showing a
    quote, a mid-call change, the updated read-back, confirmation, and the
    received SMS matching the read-back. Time from end of caller speech to
    start of agent speech is measured on that call and reported.

## 13. Open decisions (operator)

- D1. Model for the model adapter and its fallback.
- D2. Repository name, owner, and license.
- D3. Whether the real demo uses an invented price list or a real detailer's
  menu with permission.
- D4. Owner number for hand-off during the judging window, or callback
  message only.
- D5. Hosting provider for the server.
