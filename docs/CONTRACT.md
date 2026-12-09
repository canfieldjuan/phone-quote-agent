# Phone quote agent: behavioral contract

Status: PROPOSED, revision 3. Not accepted. No implementation exists.
Revision 2 answered oversight review of `0a1d90a` (R1 to R10 and three notes).
Revision 3 answers the delta review of `b859c25` (F1, F2).
Accepting this contract is the operator's decision. Implementation starts only
after that acceptance. If implementation reveals a missing decision, this file
is amended and recommitted before the behavior is coded.

## 1. Purpose and scope

A caller dials a Twilio phone number and gets a price quote for mobile auto
detailing by talking to a voice agent. The caller can change any answer at any
time. After the caller confirms the quote and agrees to a text, they receive
the quote by text message.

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
| Call session (our code) | All per-call state, every decision that changes the quote, everything spoken about money, every fixed line | Accept a value it has not validated |
| Quote form (our code) | The selection: vehicle class, package, add-ons, and its version number | Hold a value outside the menu |
| Price functions (our code) | Every price | Read anything except their arguments and the menu |
| Model adapter | Turning caller speech into proposals and conversational replies | Set, compute, or speak a price; change state directly |
| SMS sender (our code) | Sending the confirmed quote | Send anything not built from a confirmed snapshot |

The model is replaceable. Nothing in this contract depends on which model is
used. The model adapter has exactly one input (the model view defined in 6.3)
and one output (zero or more proposals plus reply text).

## 3. The menu and the price table

The menu is a closed configuration file loaded and validated once at startup.
It is immutable while the process runs. A process with an invalid menu refuses
to start.

Shape:

- `vehicle_classes`: closed list of items. Sample ids: `sedan`, `suv`,
  `truck`, `van`.
- `packages`: closed list of items. Sample ids: `exterior`, `interior`,
  `full`.
- `add_ons`: closed list of items. Sample ids: `pet_hair`, `engine_bay`,
  `headlight_restoration`, `clay_wax`, `odor_treatment`.
- Every item is `{id, label, description}`. `label` is the name spoken and
  texted. `description` is what the model reads to match caller speech to the
  item.
- `base_price_cents[vehicle_class][package]`: one positive integer for every
  pair. A missing pair is a startup failure.
- `add_on_price_cents[add_on][vehicle_class]`: one positive integer for every
  pair. A missing pair is a startup failure.
- `menu_version`: a hash of the canonical file contents.

All ids, labels, descriptions and prices in this repository are invented
samples. They are not any real business's rates.

Validation at startup:

- ids are unique across the whole menu and match `^[a-z][a-z0-9_]{0,31}$`;
- every `label` is one printable line of 1 to 40 characters; every
  `description` is one printable line of 1 to 200 characters;
- no `label` or `description` is money-shaped (the predicate in 6.3). Labels
  reach the SMS and descriptions reach the model, so a price written into
  either would bypass I4 and I9;
- every price is an integer in `1..10_000_000`;
- no extra keys anywhere;
- both price maps are total over their id lists.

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

## 5. Price functions

Two pure functions. They are the only code that reads the price maps.

`quote(selection, menu) -> {lines, total_cents}`

- Defined only for a complete selection. Calling it on an incomplete selection
  is an error, never a partial price.
- `lines` is: one line for the package at
  `base_price_cents[vehicle_class][package]`, then one line per selected
  add-on at `add_on_price_cents[add_on][vehicle_class]`, in menu order. Each
  line carries the item's `label` and its cents.
- `total_cents` is the integer sum of the lines. No floats, no rounding, no
  tax, no discounts.
- The quote is always recomputed from the whole selection. No running total is
  ever adjusted.

`item_price(item, vehicle_class, menu) -> cents`

- `item` is a package id or an add-on id; `vehicle_class` is a vehicle class
  id. Any other argument is an error.
- Returns `base_price_cents[vehicle_class][item]` for a package and
  `add_on_price_cents[item][vehicle_class]` for an add-on.
- It does not depend on the selection. `quote` lines for the same item and
  vehicle class equal `item_price`.

## 6. Call behavior

### 6.1 States

| State | Meaning |
|---|---|
| `COLLECTING` | Selection incomplete, or complete but not yet heard in full |
| `READ_BACK(v)` | The quote for version `v` was spoken and not interrupted |
| `CONFIRMED(v)` | The caller confirmed version `v` after hearing it |
| `HANDOFF` | The call is being passed to a person |
| `ENDED` | Terminal |

Two further per-call fields: `pending_read_back` (a version or none) and
`sms_consent` (`unknown`, `granted`, `declined`; starts `unknown`).

### 6.2 Transitions

1. An accepted change that increments `version` moves the call to
   `COLLECTING` from any of `COLLECTING`, `READ_BACK`, `CONFIRMED`, and clears
   `pending_read_back`. This is the rule that cancels a confirmation.
2. When the selection is complete, the state is `COLLECTING`, and
   `pending_read_back` is none, the call session speaks the read-back for the
   current version (6.3) and sets `pending_read_back` to that version when the
   last read-back token has been sent to Twilio.
3. An `interrupt` message from Conversation Relay while `pending_read_back` is
   set clears it. The state stays `COLLECTING`, and rule 2 speaks the
   read-back again after the caller's interruption has been handled.
4. When a final `prompt` (`last: true`) arrives while `pending_read_back` is
   `v` and `v` is the current version, and the utterance it ends is
   **eligible**, the state becomes `READ_BACK(v)` and `pending_read_back` is
   cleared, before that prompt is processed. This is the only way to reach
   `READ_BACK`.

   An utterance runs from its first observed caller activity (8) to its final
   `prompt`. It is eligible only if that first activity was observed after the
   read-back's audio could have started: later than `playback_start_allowance`
   after the first read-back token was sent. The allowance is configuration
   (default 2.5 seconds) and must cover text-to-speech start-up plus the delay
   before a partial prompt reports speech. An utterance that is not eligible,
   including one already in progress when `pending_read_back` was set, neither
   promotes the state nor clears `pending_read_back`. It is processed as an
   ordinary turn, and a `confirm` proposed from it is rejected by rule 5.
5. A confirmation is accepted only when the state is `READ_BACK(v)`, the
   confirmation names version `v`, and `v` equals the current `version`. Any
   other confirmation is rejected and changes nothing.
6. On `CONFIRMED(v)` the call session takes an immutable **snapshot**:
   `{call_sid, version, selection, lines, total_cents, menu_version}`.
7. A hand-off request moves any non-terminal state to `HANDOFF`.
8. A caller hang-up or a closed connection moves any state to `ENDED`.

**What rules 3 and 4 can and cannot see.** The server is not told when agent
audio starts or ends by any message documented on the pages read so far. Rules
3 and 4 are a proxy built from documented messages, and they rest on two
things the docs do not state outright:

- when a caller talks over agent speech that is playing, the `interrupt`
  message arrives before the final `prompt` for that speech;
- read-back audio starts within `playback_start_allowance` of its first token
  being sent.

The class this proxy can miss is speech that begins before the read-back audio
starts but is first reported after the allowance has passed. That caller could
be recorded as having heard a quote they did not hear.

The stronger mechanism is an agent-speech-ended signal from Conversation
Relay. The `events` attribute offers `speaker-events` and `tokens-played`, but
their message shapes are not in the docs pages read. Section 12 item 12
requires a real-session trace that captures them and tests both assumptions
above. If the trace shows a usable speech-ended signal, rule 4 is amended to
promote only after that signal for the read-back, and the allowance is
removed. If the trace disproves either assumption, this contract is amended
before the state machine is built on it.

### 6.2a When the agent has finished speaking

Silence handling (7) and rule 4 both need "the agent has finished speaking".
One definition serves both.

- If the trace in section 12 item 12 shows a speech-ended signal, that signal
  is the definition, by amendment.
- Until then the call session uses an estimate. For each stretch of agent
  speech: `estimated_end = time the first token was sent +
  playback_start_allowance + characters sent x per_character_duration`.
  `per_character_duration` is configuration (default 75 milliseconds), set
  slower than real speech on purpose so the estimate errs late.
- Tolerance: the estimate may be late by up to 30 percent of the speech
  length and must not be early. The trace measures real start delay and speech
  rate, and the defaults are corrected from it.
- The silence clock (7) starts at `estimated_end` of the agent's last speech.
  It never starts at token send.

### 6.3 Who speaks about money

**Templates.** Every utterance that contains a price is produced by the call
session from a fixed template filled with `quote` or `item_price` output. This
covers the read-back and answers to "how much is X".

**The model view.** The model adapter's input is built from typed call events,
not from a transcript of what was spoken. The events are: caller speech (text
from Twilio), model reply text that was forwarded, proposal outcomes, and
markers for fixed lines. A templated money utterance appears only as a marker
such as `quote_read(version)` or `price_spoken(item, vehicle_class)`. No event
type has a field that holds an amount, and the menu the model sees is ids,
labels and descriptions with no price maps. There is nothing to redact,
because text containing a system-produced price is never constructed for the
model.

Caller speech is passed through as Twilio transcribed it, so a number the
caller says does reach the model. That is the caller's number, not ours (I9).

**Price questions.** To answer a price question the model emits
`say_price(item)`. The call session validates `item`, and if `vehicle_class`
is set it speaks the template filled from `item_price`. If `vehicle_class` is
unset it asks for the vehicle instead.

**Amounts the caller states.** The model is instructed never to agree with,
deny, or repeat an amount a caller says ("so that's a hundred bucks, right?").
It answers with `say_price` or lets the read-back speak. This rule depends on
the model following its instructions. It is not enforced by code: a reply of
"yes, exactly" contains nothing a filter can catch. The live proof (section 12
item 11) includes this case.

**Backstop.** One named predicate, `is_money_shaped(text)`, is true when the
text contains a currency symbol or any of the words `dollar`, `dollars`,
`buck`, `bucks`, `cent`, `cents` (case-insensitive, whole words). Model reply
text is checked sentence by sentence before it is sent to Twilio. A
money-shaped sentence is not spoken; the call session speaks a fixed neutral
line instead and records the event. Plain numbers pass, so "a 2019 Tahoe, got
it" is spoken. The predicate does not catch an amount said without a money
word ("one fifty"). It is a backstop only. The enforcing mechanism is that the
model has no prices.

### 6.4 What the model can propose

A closed set, each with a strict schema whose id fields are enums generated
from the menu:

- `set_vehicle_class(id)`, `set_package(id)`, `add_add_on(id)`,
  `remove_add_on(id)`
- `say_price(item)`
- `confirm(version)`
- `set_sms_consent(granted)` with `granted` a boolean
- `decline_off_menu()`: the caller asked for something the menu does not
  cover
- `request_handoff(reason)` with `reason` in `caller_asked`,
  `cannot_understand`

The call session validates every proposal again against the menu and the
state, whatever the schema guaranteed. A proposal that fails validation is
rejected, the rejection is returned to the model as a tool error, and nothing
else changes. Proposals from one model response are applied in order; a
rejected one does not stop later ones.

`decline_off_menu` makes the call session speak a fixed line: it cannot quote
that, the current quote is unchanged, and a person can help if the caller
wants. It changes no state. Requests outside the menu (a boat, an RV, a second
vehicle, a discount) never get an improvised price and never end the quote in
progress.

### 6.5 SMS

- **Recipient.** The caller's own number from Twilio's `setup` message. A
  number spoken during the call is never used. If that number is withheld or
  not a valid E.164 number the call is **not textable**: no consent question
  is asked, no SMS is attempted, and the agent says the quote cannot be
  texted.
- **Consent.** Per call. On entering `CONFIRMED(v)` with `sms_consent`
  `unknown` on a textable call, the call session asks a fixed permission
  question. The caller's answer reaches the call session only as
  `set_sms_consent(granted)`, which sets `granted` or `declined`. It is
  accepted in any non-terminal state and can be changed later in the call.
  Whether the caller really agreed depends on the model reporting it
  faithfully; code does not check it. The worst case is one unrequested text
  of the caller's own quote to the caller's own number.
- **Trigger.** A text for version `v` is sent when, and only when, the state
  is `CONFIRMED(v)`, `v` is the current version, `sms_consent` is `granted`,
  the call is textable, and no text has been sent for `(call_sid, v)`. That
  condition is evaluated at two moments: on entering `CONFIRMED(v)`, and on
  `sms_consent` becoming `granted`.
- **Body.** Built only from the snapshot for `v`. It lists each line and the
  total and states that this is an estimate for the vehicle described. If an
  earlier version was texted in this call, it says this text replaces the
  earlier one.
- **Once.** At most one SMS per `(call_sid, version)`. There is no other cap:
  each newly confirmed version is texted, so the last text the caller holds is
  the last quote they confirmed.
- **Failure.** If Twilio rejects the send, the agent tells the caller the text
  failed. No automatic retry.

### 6.6 Hand-off

- Hand-off happens when the caller asks for a person or accepts the offer of
  one (`caller_asked`), when the model cannot make progress
  (`cannot_understand`), or when the call session itself gives up on the model
  (`agent_unavailable`, 7). `agent_unavailable` is set only by the call
  session and is not in the model's enum.
- The call session sends Conversation Relay an `end` message with
  `handoffData` carrying the reason code. The `<Connect>` action handler
  returns TwiML that dials the configured owner number.
- If no owner number is configured, or the dial is not answered, the caller
  hears a fixed line saying no one is available right now and asking them to
  call again, and the call ends. The line promises no callback: this system
  keeps no caller number to call back (11). Sending the owner the caller's
  number so a callback is possible is operator decision D4 and needs an
  amendment to 6.6 and 11.

### 6.7 Opening line

The first thing the caller hears is one fixed line spoken by the call session.
Its wording, including whether it says the agent is automated and that prices
are samples, is operator decision D6.

## 7. Failure cases

| Case | Required behavior |
|---|---|
| HTTP webhook with a missing or invalid `X-Twilio-Signature` | `403`, nothing processed |
| WebSocket handshake with a missing or invalid `X-Twilio-Signature` | Handshake refused |
| Twilio auth token not configured | Process refuses to start |
| Model proposes an id outside the menu | Rejected (4, 6.4); state unchanged |
| Model confirms a stale or never-heard version | Rejected (6.2 rule 5) |
| Model returns no usable output, errors, refuses, or exceeds the reply deadline | Caller hears a fixed "one moment" line once; the turn is retried once; a second failure triggers hand-off with reason `agent_unavailable` |
| Caller interrupts the agent | Current speech stops; any in-flight model request for the older turn is abandoned and its result is discarded (8). The caller's words from the abandoned turn stay in the model view, so a change they asked for is proposed again on the next turn |
| Caller is silent after the agent has finished speaking (6.2a) | Re-prompt 10 seconds after that point and again at 20 seconds; at 30 seconds a goodbye line and the call ends. All three intervals are configuration. Any caller activity (8) cancels the pending timers. A re-prompt is itself agent speech, so the clock for the next interval is measured from its own finish |
| Connection closes or caller hangs up before a send was decided | No SMS. Call state is discarded |
| Connection closes after a send was decided (6.5 trigger) | That send still completes once |
| Conversation Relay `error` message | Logged with its description; the call continues unless Twilio ends it |
| Malformed or unknown message from Twilio | Ignored and logged; state unchanged |
| Call exceeds 10 minutes | Goodbye line and the call ends |
| More than the configured number of concurrent calls | New call hears a fixed busy line and ends |

## 8. Concurrency model

- State is per call, keyed by `callSid`, held in memory. Calls share nothing
  mutable except the admission count below. The menu is shared and immutable.
- Each call has one event queue and one consumer. Twilio messages, model
  results, and timers are all events on that queue. State is changed only by
  that consumer, one event at a time.
- **Turn number.** A final `prompt` or an `interrupt` advances it.
- **Activity number.** Any message that shows the caller is active advances
  it: a `prompt` (partial or final), an `interrupt`, or a `dtmf`. The TwiML
  sets `partialPrompts="true"` so that partial prompts arrive while the caller
  is still speaking. A caller who has begun speaking but whose first partial
  prompt has not arrived yet is not visible to the server; that window is the
  speech-to-text delay and is accepted.
- **Every deferred event is stamped and checked.** A model result carries the
  turn number it was requested for and is discarded whole (no proposals
  applied, no text spoken) when that is not the current turn. The model
  reply deadline is stamped with the turn number too, so a partial prompt
  during a slow model call does not cancel it. A silence timer carries the
  activity number at which it was set and is discarded when that is not the
  current activity number. No deferred event acts on state it was not
  scheduled against.
- SMS sending is keyed by `(call_sid, version)` and checked-and-recorded by
  the call's single consumer before the send, so two events cannot both send.
- **Admission.** The concurrent-call cap is decided at the voice webhook. The
  webhook reserves a slot in one process-wide counter before it returns TwiML
  that connects the call; when the cap is reached it returns the busy line
  instead. The reservation is released when the call reaches `ENDED`, or after
  a fixed timeout if its WebSocket never connects. Check and reserve happen
  with no await between them, so simultaneous calls cannot all pass the count.
- State for a call is removed when the call reaches `ENDED` and any decided
  SMS send has completed or failed.
- One server process. A process restart drops all live calls. That is accepted
  for V1.

## 9. Invariants

I1. Every amount spoken or texted is the output of `quote` or `item_price`
    under the loaded menu: a `quote` of a selection that existed in this call,
    or an `item_price` for a menu item and the vehicle class set when it was
    spoken.
I2. No state field holds an id outside the menu.
I3. A snapshot exists only for a version that reached `READ_BACK` through
    6.2 rule 4 (read back, not interrupted, and followed by an eligible
    utterance) and was then confirmed while still current.
I4. An SMS body is a function of one snapshot, the menu labels, and whether an
    earlier version was texted. Nothing else.
I5. At most one SMS per `(call_sid, version)`; the recipient is always the
    caller's own number.
I6. `version` increases by exactly 1 on each effective change and never
    otherwise.
I7. A deferred event (model result or timer) scheduled against an older turn
    or older activity has no effect.
I8. No unsigned request changes state or receives call data.
I9. The model's input never contains a price produced by this system.
I10. A text is sent only for a version that is confirmed and current, with
     consent granted, at the moment the send is decided.

## 10. Restrictions and why they exist

| Restriction | What it costs | Need it serves |
|---|---|---|
| Answers only from the menu | Unusual vehicles get no price; a person is offered | I1, I2: a price must exist for every accepted selection |
| One vehicle per call | Two-car households need a person or a second call | V1 scope; a multi-vehicle form is additive later |
| SMS only to the caller's number, with permission | No "text my spouse" | Stops the public demo line being used to text arbitrary numbers |
| Silence ends the call after 30 seconds and two re-prompts | A caller away longer than that must call again | A dead line would otherwise hold a call slot and bill Twilio minutes up to the 10-minute cap. Intervals are configuration |
| 10-minute call cap, concurrency cap | Rare long calls are cut off | Bounds Twilio and model spend through the judging window |
| Model never sees prices | Price answers are templated, less conversational | I1, I9 |
| Money-shaped model sentences are replaced | A harmless sentence using a money word is not spoken | Backstop behind I9; narrowed to money words so vehicle years pass |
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
   and a passing case, including a money-shaped label and a money-shaped
   description.
2. **Price functions**: every `vehicle_class x package x add-on subset` of the
   sample menu compared against an independently written sum; incomplete
   selections raise; `item_price` for every item and vehicle class equals the
   matching `quote` line; invalid `item_price` arguments raise.
3. **Quote form**: each operation with a menu id, a non-menu id, and a no-op;
   `version` checked after each (I2, I6).
4. **State machine**: a replay harness that feeds scripted Conversation Relay
   messages and scripted model outputs, with no network. Required scripts:
   happy path; change after read-back; change after confirmation (confirmation
   cancelled, new read-back required); interrupted read-back then "yes"
   (rejected, read-back repeated); "yeah" whose first activity came before
   the read-back was sent, and "yeah" whose first activity came inside the
   playback start allowance (neither promotes; `confirm` rejected;
   `pending_read_back` kept; a later eligible "yes" confirms); confirm with
   stale version (rejected);
   confirm before any read-back (rejected); off-menu request (fixed line,
   quote and state unchanged).
5. **Money channel**: (a) the model view is built from typed events and no
   event type or menu view has a field for an amount, asserted on the types
   and on the view of a full scripted call; (b) every templated money
   utterance in that call appears in the view only as its marker; (c) the
   backstop blocks a sentence for each trigger and passes "a 2019 Tahoe, got
   it" and one other digit-bearing sentence.
6. **Concurrency**: a late model result for an older turn is discarded; a
   silence timer set before caller activity is discarded, including the
   ordering "goodbye timer due, partial prompt already arrived" (I7); a long
   read-back followed by silence produces no re-prompt before the read-back's
   estimated end plus the first interval; a partial prompt during a slow
   model call does not cancel the reply deadline; two
   confirmation events for one version produce one SMS (I5); two simultaneous
   webhooks at cap minus one admit exactly one call.
7. **SMS**: body equals the template applied to the snapshot (I4); consent
   then confirm, and confirm then consent, each send exactly once; declined
   consent sends nothing; consent granted while a newer unconfirmed version is
   current sends nothing (I10); a second confirmed version sends a
   "replaces" text; withheld number and Twilio send failure behave as in 6.5.
8. **Signatures**: valid, missing, wrong, and tampered-body cases on every
   HTTP route and on the WebSocket handshake (I8); missing auth token refuses
   to start. The WebSocket check is also proven against a handshake captured
   from a real Twilio session, because the docs read so far do not say which
   URL and parameters are signed.
9. **Every row of section 7** has at least one test that fails when the
   behavior is removed.
10. **Mutation check**: for each invariant I1 to I10, removing the enforcing
    code makes at least one test fail. Survivors are explained or fixed.
11. **Live proof**: one recorded real call on a real Twilio number showing a
    quote, a mid-call change, the updated read-back, confirmation, consent,
    and the received SMS matching the read-back. In the same or a second
    recorded call, the caller states a wrong amount and asks the agent to
    agree; the agent does not agree and the correct amount is spoken from a
    template. Time from end of caller speech to start of agent speech is
    measured and reported.
12. **Conversation Relay trace**: messages captured from a real session
    showing (a) `interrupt` arriving before the final `prompt` when the caller
    talks over agent speech, (b) no `interrupt` when the caller waits for the
    agent to finish, (c) partial prompts arriving before the final `prompt`
    with `partialPrompts="true"`, (d) the caller speaking after the last
    read-back token is sent and before audio starts, recording whether an
    `interrupt` arrives and whether the read-back still plays, (e) every
    message received with `events` set to `speaker-events` and
    `tokens-played`, to establish whether a speech-ended signal exists and
    its shape, and (f) measured delay from first token sent to audio start,
    and speech length against characters sent, for the defaults in 6.2 and
    6.2a. This is required before the state machine in 6.2 is treated as
    settled.

## 13. Open decisions (operator)

- D1. Model for the model adapter and its fallback.
- D2. Repository name, owner, and license.
- D3. Whether the real demo uses an invented price list or a real detailer's
  menu with permission.
- D4. Owner number for hand-off during the judging window, and whether the
  owner is sent the caller's number so a callback can be promised (6.6).
- D5. Hosting provider for the server.
- D6. The opening line: whether the agent says it is automated and that prices
  are samples (6.7).
