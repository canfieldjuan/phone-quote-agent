# Phone quote agent: build sheet

Status: FIXED. The operator accepted it on 2026-12-09. Changes follow section 2.
Written by the oversight session on 2026-12-08.
Pinned contract: `docs/CONTRACT.md` revision 4 at `d24f48a` (oversight PASS and
operator accepted 2026-12-09; on `main` as `a431516`). Revision 3 at `ebde699`
was the pinned contract through slice 3.

This sheet says what gets built, in what order, and what proves each piece.
`docs/CONTRACT.md` says how the agent must behave. Where they disagree, the
contract wins and this sheet gets amended.

## 1. How this sheet is used

- The coding session builds only what is on this sheet, in this order.
- The oversight session reviews every pull request against the slice it names
  and the contract sections that slice lists.
- This sheet does not track progress. Progress is the pull request list and
  the oversight review records. That keeps this file unchanged while work
  lands.

## 2. Changing it

- New work, a dropped slice, or a changed order: amend this sheet in its own
  commit, oversight reviews it, the operator accepts it, then the work starts.
- New or changed behavior: amend the contract first, in its own commit, under
  the same review and acceptance. Never in the same commit as code.
- A pull request that needs something not on this sheet stops and asks.

## 3. What is fixed

| Item | Value | Source |
|---|---|---|
| Product | Inbound phone quote agent that texts the confirmed quote | Contract section 1 |
| Sample business | Mobile auto detailing | Operator, 2026-12-08: "auto detailing is fine" |
| Voice layer | Twilio Conversation Relay | Contract section 1 |
| Code base | The existing local repository, pushed to a new public one. No code from any other project | Coding session recommendation, hackathon rules |
| Prices | Invented samples unless D3 says otherwise | Contract section 3 |
| V1 scope | One inbound call, one vehicle, one quote that can change, a text of each confirmed version, a spoken end to a call the agent cannot finish. No call is passed to a person (contract revision 32) | Contract sections 1 and 6.5 |
| Not in V1 | Booking, payment, calendars, outbound calls, several vehicles, other languages, customer records | Contract section 1 |

## 4. Hackathon facts

Reported by the coding session from `twilio.devpost.com/rules` on 2026-12-08.
Oversight has not re-read the rules page.

- Submissions close 2027-01-25, 5:00 pm PT.
- The agent's number must stay reachable through 2027-02-16.
- The repository must be public, with a license file that shows in the
  repository's About section.
- Demo video under 3 minutes, a text description, and a number judges can dial.
- Work must be new or significantly changed after 2026-12-01.
- Official Rules section 4: "Some Twilio features, including Conversation
  Relay, are not available on trial accounts."
- A promo code (USD 25, one per entrant, first come first served) must be
  requested by 2027-01-22 noon PT; none are fulfilled from 2026-12-23 to
  2027-01-04.

Checked by oversight in Twilio's docs on 2026-12-08: the Twilio account must
accept the Predictive and Generative AI/ML Features Addendum in the console
before Conversation Relay works.

## 5. What the operator provides

Nothing here is created or bought by either session without the operator's go.

| Needed | For |
|---|---|
| A Twilio account that is not a trial account, with the addendum accepted, and one phone number | Slice 3 onward |
| Permission to run a temporary tunnel from the dev machine for test calls | Slice 3 |
| The public repository (D2) and the go to push the existing history | Slice 1 |
| A model API key, supplied through the environment | Slice 7 |
| A host for the server (D5) | Slice 8 |

## 6. Decisions still open (operator)

Each one blocks the slice named beside it, not the slices before it.

A decision recorded in contract section 13 is marked here with its date; the
contract holds the wording.

| Id | Decision | Blocks | Decided |
|---|---|---|---|
| D1 | Model and its fallback | Slice 7 | 2026-12-10 |
| D2 | Repository name, owner, license | Slice 1 | |
| D3 | Invented price list or a real detailer's menu with permission | Checkpoint B | 2026-12-10 |
| D4 | Owner number for hand-off, and whether the owner is sent the caller's number so a callback can be promised. Dropped by contract revision 32: no number is dialed | Slice 10 | 2026-12-11 |
| D5 | Hosting provider | Slice 8 | 2026-12-11: Render |
| D6 | Opening line: whether the agent says it is automated and that prices are samples | Slice 6 | 2026-12-10; amended 2026-12-16 (contract revision 19) |

## 7. Slices

One slice is one pull request, or several when it would pass about 1,000 lines
including tests. Every pull request title starts with its slice number.
Evidence numbers are items in contract section 12.

| # | Slice | Contract sections | Done when |
|---|---|---|---|
| 0 | Contract and this sheet accepted | all | The operator accepts both in their own words |
| 1 | Repository: push the existing local history to the new public repository; add license, README stub, Python project, test runner, CI on every pull request, example config with no secrets | 11 | CI runs and passes; license shows in About |
| 2 | Menu, quote form, price functions. No network | 3, 4, 5 | Evidence 1, 2, 3 |
| 2a | Menu rules added by contract revision 4: non-empty vehicle classes and packages, no leading or trailing space in labels and descriptions. No network | 3 | The added cases of evidence 1 |
| 3 | Conversation Relay trace, under the rules in section 8. Then the contract amendment that follows from it | 6.2, 6.2a, 6.2b, 7 (silence row), 8 | Evidence 12, and the captured handshake for evidence 8. Oversight reviews the trace. Contract 6.2 and 6.2a are confirmed or amended, the notes in the oversight review of `ebde699` are folded in, and the operator accepts the amendment |
| 4 | Call session state machine and the replay harness, with a scripted model, including the off-menu line. No network. Does not start before slice 3 is done | 6.1, 6.2, 6.2a, 6.4, 8 | Evidence 4, and the stale model result, reply deadline and speech watchdog scripts of evidence 6 |
| 5 | Money channel: `amount_words`, price templates, the model view, the backstop | 6.3 | Evidence 5, and the `amount_words` part of evidence 2 |
| 5d | Reply speech added by contract revisions 13 and 14: notes in parentheses are not spoken, a decline-only response's reply text is not spoken, and the call session asks the next question when no spoken reply text asks the caller anything. The model run is made again for the situation whose history changes, with the operator's go. The silence clock for a response that says nothing is built in slice 10. Before checkpoint A | 6.3, 6.4 | Evidence 5 (i), (j) and (k), and the adapter replay passing against the remade recordings |
| 5e | The current quote in the model's input, added by contract revision 15: a current-quote event just before each caller speech event, shown as a note right before the caller's words, and a read-back note that names what was read. The recording tool gains the change-of-mind situations of evidence 15, and the model run is made again whole, with the operator's go. Before checkpoint A | 6.3 | Evidence 5 (l) and 15, and the adapter replay passing against the remade recordings |
| 5f | Reply text that narrates the call (issue 55). In the third recorded model run, two production answers to a change of mind, out of 70 from both models, described the call in the third person ("The caller wants to drop all three add-ons…"). Both came from the primary model (D1). They have no parentheses, so they are spoken. Contract revision 17 traces both to the model's input, whose notes and system prompt name the speaker "the agent", and gives the model one voice: the system prompt tells it that it is the voice the caller hears, and every note that reports speech to the caller names the model as the speaker. The code follows it, and the model run is made again whole, with the operator's go. Before checkpoint B, because the live proof, the demo call and the judges' calls all reach the primary model, and B must prove the build they reach. It does not block checkpoint A | 6.3 | Evidence 17, and the adapter replay passing against the remade recordings. No production answer is spoken as third-person narration, or a revision has the operator accept each row that is, by name |
| 5g | What the caller hears, from contract revisions 19, 20, 21, 22, 23, 24 and 25. The business name lives in the menu file, and the opening line is the after-hours line. The model states no fact about the business beyond the menu. The add-on question is asked once, before the first read-back, and that read-back waits for the caller's answer. A caller who answers it only by asking add-on prices hears the prices and a follow-up. Price answers do not say how prices are found. The model calls a tool only for what the caller asked, asks nothing in a reply the add-on question or the read-back follows, and never says what is said for it next (revision 22). The model's input speaks of the caller as "they", and a spoken sentence that names the caller is removed (revision 23). The system prompt tells an off-menu request apart from a question about hours or place, and the reply text of a response that changes the quote with a read-back owed is not spoken (revision 24), and neither is one that completes the quote before the add-on question (revision 25). One code change, then the model run is made again whole with the operator's go, and the narration list of evidence 17 (d) is read again. The fifth, sixth and seventh runs' findings sent it back for revisions 22, 23 and 24, so the run is the eighth, and the fifth, sixth and seventh runs' files are committed first in its pull request, in that order, with the files of the off-menu probe (evidence 21, 22 and 23). The eighth run's finding is fixed by revision 25 in the call session, which changes no request, so the eighth run's files stay the recordings and are read again under it (evidence 24). Deployed after it merges. The text message's demo statement (6.5) is built in slice 9. Before checkpoint B, because the demo call and the judges' calls hear it | 3, 6.1, 6.2, 6.3, 6.7 | Evidence 13, 18, 19, 20, 21, 22, 23 and 24, and the adapter replay passing against the remade recordings |
| 6 | Twilio edge: signed webhook that returns TwiML, the opening line, signed WebSocket handshake, message parsing, wiring to the call session | 6.2b, 6.2c, 6.7, 7 (signature rows), 8 | Evidence 8, 13 and 14 |
| 7 | Model adapter: tool schemas generated from the menu, the proposal recorded in each outcome and each outcome returned to the model, streamed replies, stale-turn discard, a request cancelled at its reply deadline, model-failure row, the model key and model rows | 2, 6.3 (proposal outcome), 6.4, 7, 8 (model request lifetime) | Adapter tests pass against recorded model outputs; evidence 5 (g) and (h) and the model-request-lifetime part of evidence 6 |
| 7f | The model client's environment, added by contract revision 16 (issue 44): the model host fixed in code, the refusal to start with `ANTHROPIC_CUSTOM_HEADERS` set, the library's two loggers held at warnings, and its tracing off. No model request changes, so there is no model run. Before slice 8, which puts the server in an environment set on the host | 7, 11 | Evidence 16, and the adapter replay passing against the committed recordings unchanged |
| 8 | Deployment on Render (D5): public https and wss, secrets from the environment, the number pointed at it, the request body cap, exactly one instance with no autoscaling | 7 (request body row), 8 (one instance), 11 | A signed request from Twilio reaches the deployed server; the request-body part of evidence 8 |
| A | **Checkpoint: first live call, no text yet** | | A real call gets a quote, a mid-call change, the new read-back and a confirmation. Delay from end of caller speech to start of agent speech is measured |
| 9 | Text message and consent | 6.5 | Evidence 7, and the one-SMS script of evidence 6 |
| 10 | The remaining failure rows: silence, call cap, concurrency cap. The dial of the old hand-off is dropped (contract revision 32, 6.6); its closing lines are built with that revision | 6.2a, 6.6, 7, 8 | Each of those rows has a test that fails when the behavior is removed; the silence and admission scripts of evidence 6 |
| 11 | Evidence closure | 12 | Evidence 9 and 10 |
| B | **Checkpoint: live proof** | 12 | Evidence 11, on the deployed number |
| 12 | Submission: README, architecture diagram, demo video, text description. The demo video is built around one call in which the caller changes their mind three times and still gets an exact quote. The call is a real call to the deployed number. Any cut inside the call is marked on screen, and the uncut recording is linked in the text description, so a viewer can check that the quote shown is the one the caller heard. The text description and the video description each carry the statement that contract 6.7 requires wherever the number is published. A take in which the caller hears a wrong line is recorded again. If the video shows a caller's "yes" to a read-back they talked over, it says that the call session refuses that "yes" (contract 6.2 rule 5). The model does not: in the third recorded model run, both models tried to confirm the unheard read-back every time | 6.7 | Submitted on Devpost; number confirmed reachable; the video shows the three changes, the read-back of the final quote and its confirmation; the text description and the video description carry the 6.7 statement |

Slice 2 needs no Twilio account and no model, and can run while slice 3 waits
on the account. Slice 3 comes before the state machine because two contract
rules rest on Conversation Relay behavior that Twilio's docs do not spell out.
Checkpoint A comes before the text message, hand-off and hardening on purpose:
prove the call end to end first.

## 8. Rules for the slice 3 trace

The trace server is a throwaway logging tool, not product code. It runs
before we know how the WebSocket handshake is signed, so it is bounded:

- It is up only while a test call is being made, and the tunnel is closed
  afterwards.
- Its voice webhook verifies Twilio's signature, which is documented. An
  unsigned request gets `403`.
- The WebSocket address it hands to Twilio carries a random path segment made
  fresh for each run. A connection on any other path is refused.
- It keeps nothing except the trace.
- The raw trace holds real phone numbers, the call and account identifiers,
  the signature header and the tunnel address. It is kept outside the
  repository and is never committed.
- Only a redacted trace is committed, with those values replaced. Oversight
  compares the redacted trace against the raw one before it passes the slice.
- The tool is committed under `tools/`, outside the product package, so the
  trace can be repeated.

## 9. Rules for every pull request

- It names its slice and changes nothing outside that slice.
- It does not change `docs/CONTRACT.md` or this sheet. The slice 3 contract
  amendment is the one exception and is its own commit.
- Every guard has a test that passes good input and a test that rejects bad
  input.
- No secrets, real phone numbers or real prices are committed.
- The review request to oversight names the repository, the pull request, the
  exact head commit, what changed, and what was run. A verdict covers only
  that commit.
- Merge follows the operator's standing rule: required checks green, oversight
  PASS on the exact head, no unresolved review threads.

## 10. Dates

Targets. These are oversight's recommendation, left to stand when the operator
accepted this sheet on 2026-12-09. Changing one follows section 2:
slice 3 trace by 2026-12-15, Checkpoint A by 2026-12-22, slices 9 to 11
merged by 2027-01-10, Checkpoint B by 2027-01-15, submission by 2027-01-22.
