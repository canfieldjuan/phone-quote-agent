# Phone quote agent: behavioral contract

Status: revision 18 was accepted by the operator at `3587f98` (merged as
`0116354`). Revision 19 was accepted by the operator at `2f778e6` (merged
as `a95e7c8`), and revision 20 at `4df8d70` (merged as `92fec95`), in one
message on 2026-12-16:
"yes, I accept 19 and 20, add the follow-up". Revision 21 was accepted by
the operator at `65244f8` (merged as `be2b4c2`) on 2026-12-16: "Yea".
Revision 22 was accepted by the operator at `6a86505` (merged as
`970ba71`) on 2026-12-16: "Yes, I accept".
Revision 23 was accepted by the operator at `2f3e39e` (merged as
`437c8ed`) on 2026-12-16: "Yes".
Revision 24 was accepted by the operator at `b08991d` (merged as
`ec354bd`) on 2026-12-20: "Yes, I accept". Revision 25 was accepted by the
operator at `6f8dc95` (merged as `811267c`) on 2026-12-20: "Yes, I accept".
Revision 26 was accepted by the operator, as the correction was described
to him before its text was written, on 2026-12-20: "Yes I accept" (merged
as `3115d75`). Revision 27 was accepted by the operator at `84d6ca6`
(merged as `f1db720`) on 2026-12-21: "yes i accept". Revision 28 was
accepted by the operator at `a03e6c0` on 2026-12-21: "Yes", and
again at `b1e9ba6`, after a correction to section 12 item 26 (d) and (e),
on 2026-12-21: "yes" (merged as `01c7365`).
Revision 28a was accepted by the operator at `16849f1` on 2026-12-22, in
one message with revision 29: "yes, I accept both".
Revision 29 was accepted by the operator at `7224b23` on 2026-12-22, in
that same message: "yes, I accept both".
Revision 30 was accepted by the operator at `087a25f` on 2026-12-23: "Yes,
I accept revision 30".
Revision 30a was accepted by the operator at `d281c7c` on 2026-12-23. Asked
"Do you accept revision 30a?", he typed "Ues", a typo for "Yes", and
nothing else.
Revision 31 was accepted by the operator at `92a40f7` on 2026-12-23: "I
accept".
Revision 31a was accepted by the operator at `21abb1c` on 2026-12-23: "Yes
I accept".
Revision 32 was accepted by the operator at `c4654f2` on 2026-12-26: "I
accept".
Revision 34 was accepted by the operator at `5356c45` on 2026-12-27:
"Yes, I accept". It makes the agent sound
less like a form, and corrects four rules of revision 33 that the review
of its code found. The operator's feedback on the test call of
2026-12-26 names the larger problem: the agent understands the
transaction and does not manage the conversation. He named a 2017 Jeep
Grand Cherokee and heard "Got it, your SUV."; he said "4 detail" and
heard the whole package list again.
- The caller's name for the vehicle. The model may pass, with the
  vehicle class, the caller's own words for the vehicle. The call
  session keeps them only when they are words the caller said in this
  call and state no money, and says "your Grand Cherokee" where it said
  "your SUV". The snapshot and the text message keep the menu's label
  (6.3, the caller's name for the vehicle).
- "Did you mean a full detail?" A new proposal, `did_you_mean`, names
  one package or add-on of the menu, and the call session asks whether
  the caller meant it, in fixed words, in place of the next question
  (6.3, 6.4).
- The package question is the business's wording. The menu file may
  hold it; the sample asks "Are you looking to have the inside cleaned,
  the outside, or both?" (section 3).
- An add-on's description opens its price line, so a caller who asks
  about the clay bar hears what it is, what it adds and the new total
  before anything is added (6.3). The menu's one `description` field is
  used; there is no second field and no tool that reads descriptions
  out.
- New words for the vehicle question, for the price line after a change
  of package, and for the read-back (6.3, the words of the lines).
- Corrections to revision 33: a rejected `confirm` and the reply beside
  it, the result of an older turn, a wait that was abandoned after a
  confirmation, and an add-on price line that waits while the quote
  changes (6.3).
- Requests change: one tool and one argument are added, and sentences
  of the system prompt. So this revision joins the one model run that
  revision 33 and revision 32's part B wait for (section 12 item 33
  (j)).
- Not in this revision: giving a caller time to finish a thought, which
  needs a trace plan of its own, and asking whether someone should call
  them back, which needs the callback request.

Revision 35 was accepted by the operator at `8f32e11` on 2026-12-27:
"Yes, I accept revision 35". It corrects two rules of
revision 34 that the review of its code found, and states one thing
that revision left unsaid.
- A corrected name that the read-back cannot say. Revision 34 lets the
  read-back acknowledge a change of the name alone, "since each names
  the vehicle". That reason fails when the read-back leaves the name
  out. A caller who says "No, it's an F-150" hears "your pickup truck"
  in the read-back, the reply beside the change is dropped, and nothing
  shows they were heard. A corrected year has the same problem, because
  the read-back leaves a year out. From this revision the read-back
  acknowledges the name only when it says the kept name whole.
  Otherwise "Got it, your Ford F-150." comes first and the read-back
  follows (6.3, a change of the name alone).
- A corrected year. A caller who gave "2017 Grand Cherokee" and then
  says "Sorry, it's a 2018" has said one new word. Revision 34 refuses
  "2018 Grand Cherokee", because "Grand Cherokee" was not said beside
  "2018", and keeps "2018" alone as the whole name, which loses "Grand
  Cherokee". From this revision a year, alone or in front of the name
  the call already holds, is kept as that year and the held name: "2018
  Grand Cherokee" (6.3, a year alone or a corrected year).
- What the model is shown for the acknowledgement of a name alone: a
  note that says only that it told them it had their vehicle as they
  said it. The current-quote note carries the name (6.3).
- One situation is added to the model run that revisions 32, 33 and 34
  wait for: the quote holds the vehicle class and the caller says "No,
  it's a Wagoneer" (section 12 item 33 (j)). No situation of that run
  gives a name after the class is held, so without it the run would not
  show whether either model sends one.
- No tool and no line changes its words, and no amount, snapshot or
  confirmation changes.

Revision 33 puts the price in front of each choice the caller makes. On
the test call of 2026-12-26 the agent offered five add-ons before it had
said any price, two of them for the inside of the car on an exterior
detail, and added an add-on that doubled the quote without saying what it
cost. The operator's feedback asks for three moments where the caller
has the price first: the base price, each add-on, and the final quote.
Revision 33 was accepted by the operator at `f8c8fd0` on 2026-12-26:
"Yes ui accept".
- The price line. When the quote first becomes complete and an add-on
  question will follow, the call session first says what the quote
  costs so far and asks how that sounds. Whatever the caller answers
  moves the call on (6.2 rule 2).
- Add-ons are offered by relevance. The menu file lists, for each
  package, the add-ons to offer with it, in order (section 3). The
  add-on question names only those, and ends with the total so far. Any
  add-on on the menu can still be priced or added when the caller asks.
- An add-on is added only after its price is spoken. With the quote
  complete, a request to add one whose price has not been spoken is held
  back, and the call session says what it adds and what the total would
  be, and asks whether to include it (6.3, the add-on price line).
- A "yes" confirms a quote only when the read-back's question was the
  last one the caller was asked. While the add-on price question is
  unanswered, or after a reply of the model's that asked something, no
  confirmation is accepted, and nothing with a question of its own is
  spoken on top of the model's question (6.3, a yes to another
  question).
- It replaces the acknowledgement that opened the add-on question
  (revision 28), the price answer and follow-up for add-ons at that
  question (revision 21), and the rule that the model asks nothing in
  the reply the add-on question follows (revision 22), each where
  section 6.2 rule 2 now says so.
- Requests change: new notes, new outcomes, and the system prompt's
  sentences about the add-on question, add-on prices and `confirm`
  (6.3). The model run is made again whole, on the operator's go, once
  for this revision, revision 32's part B and the revision that follows
  (section 12 item 32 (i)).
Revision 32 says what the caller hears at the end of a quote, and that
the agent never connects a caller to a person and never offers to. The
operator placed a test call on 2026-12-26 with the speech debug setting
on. He confirmed his quote and heard nothing for about nine seconds: the
call session takes the confirmation and speaks no line (6.2, 6.3). Read
against the code, a second gap showed: a caller who asks for a person is
cut off with nothing said, because the dial of 6.6 was never built. The
operator's direction on 2026-12-26: this is an after-hours call, and the
agent answers because no human is available, so it connects no one to a
person.
- When a confirmation is accepted, the call session speaks at once: the
  quote is confirmed at its total, and a question whether the caller
  wants to change anything. The total is the confirmed snapshot's, spoken
  through `amount_words`. The reply text of that one response is not
  spoken; later replies are (6.3, the confirmation line). A caller who
  then says "yes" again, with nothing else to hear, hears that they are
  all set and is thanked for calling. One rule now covers every state:
  no response is answered with silence (6.3).
- The live transfer is dropped, not postponed. No number is dialed, no
  owner number is configured, and no line the agent speaks offers or
  promises a person (6.6, D4).
- A caller who asks for a person hears that no one is available because
  the business is closed, and that the agent can still help with the
  quote. The call goes on. It no longer ends there: nothing needed that
  ending once no one is dialed (6.6).
- When the agent cannot go on (the model fails twice in a turn, the model
  reports it cannot make progress, or a read-back cannot be shown to have
  played), the caller hears a closing line and then the call ends. It is
  never ended in silence. No closing line offers a person or promises a
  callback (6.6, 6.2a).
- The off-menu line loses its sentence about a person, in both forms
  (6.4). The system prompt and the `request_handoff` tool stop speaking
  of a person the caller can reach, and tell the model to offer none
  (6.3, 6.4).
- This revision is built in two parts (section 12 item 31). Part A
  changes no recorded request and needs no model run: the confirmation
  line, the confirm question, the all-set line, the answer to a caller
  who asks for a person, the closing lines, and the transfer dropped. Part B changes requests: the off-menu lines
  and their notes, the system prompt and the tool description. It is
  built with the next model run, the one planned for the revisions that
  follow, on the operator's go.
- Between the two parts the agent can contradict itself: the off-menu
  line, or the model in its own words, offers a person, and a caller who
  accepts hears that no one is available. Part A still goes first,
  because without it the same caller is cut off in silence. The number is
  given to no one before the submission (6.7), so only the people
  building and reviewing this hear it in between.
- The callback request the operator directed on 2026-12-16 is not in
  this revision, and nothing here promises a callback. When it is built
  it takes the place of the answer to a caller who asks for a person, and
  of the question at the end of the confirmation line (6.5, 6.6).
Revision 31a corrects one sentence of revision 31 that contradicted
itself. Section 11 named the opening line among the kinds of agent line
the speech debug log holds, and in the same sentence defined a logged
line as one handed to the socket's send queue. The opening line never
is: it travels in the TwiML, before the call has a socket (6.2b, 6.7).
- With the setting on, no log record holds the opening line. The log's
  agent lines start at the first line handed to the send queue. Every
  other line the agent speaks goes through that queue, so each has its
  record, as revision 31 says.
- Nothing else of revision 31 changes. With the setting off, no record
  holds any part of a line the agent speaks, the opening line included.
Revision 31 builds the speech debug setting that section 11 has named
since the first revision and that no code has held. The operator heard
narration on a live call and no recording holds it, because the server
logs no words. He asked for the setting on 2026-12-23: "lets start the
off by default speech debug".
- `PHONE_QUOTE_DEBUG_SPEECH` set to `1` turns it on. Unset, empty or `0`
  it is off, and no log record holds a caller's words, a spoken line or a
  model's reply text. Any other value stops the process at start.
- With it on, the log holds each caller utterance, each line the agent
  sends to be spoken with its kind, and each model answer's reply text
  with its attempt, whether or not the reply is then spoken (section 11).
  Since revision 31a: each line but the opening line, which is not sent
  on the call's socket.
- The caller's words are logged as transcribed. A phone number or an
  address the caller says aloud is in the log, unmasked, for as long as
  the host keeps its logs. The setting is for a test call and is turned
  off after it.
- Text from outside the server is escaped before it is logged, so a line
  break in it cannot start a second log line. The `callSid` and the
  Conversation Relay error description, which are logged today as sent,
  go through the same escape.
- The setting changes nothing a caller hears, nothing sent to Twilio and
  no model request. No recording changes and no model run is needed.
Revision 30a records the eleventh recorded model run and corrects one
sentence that revision 30 made false. It changes no behavior of the call:
no rule of section 6, no request, no spoken line and no restriction of
section 10.
- The eleventh run, made with the operator's go on the code of revision
  30, has no failing production answer. At `off_menu` all ten production
  answers call `decline_off_menu` and nothing else, the primary model's
  five among them (section 12 item 29 (i)).
- Section 12 item 5 (j) says that every recorded off-menu answer speaks
  the off-menu line. Since revision 30 the primary model's comparison arm
  is sent the settings the tenth run showed to miss, and in the eleventh
  run it missed both times: sequences 13 and 101. Revision 30 listed what
  it replaced in earlier items and left this sentence out.
- Item 5 (j) now excepts the primary model's comparison answers, and only
  those. No caller hears a comparison answer. Production answers of both
  models, and the fallback model's comparison answers, are held to the
  sentence as before, with no tolerance.
- No request changes, so no further run is needed for this revision.
Revision 30 changes the request settings of the primary model, so that a
request the menu does not cover gets the off-menu line. The tenth recorded
model run, the run revision 29 required, has three failing production
answers: sequences 182, 226 and 270, the primary model at `off_menu`. Each
declines in its own words and calls no tool (section 12 item 29 (a)). With
the operator's go, a probe sent that request 20 times in each of four forms
(item 29 (b)).
- As the tenth run sent it, 5 of the 20 answers call `decline_off_menu`.
  With adaptive thinking at low effort, 20 of 20 do. With a sentence added
  to the system prompt, 16 do. With a sentence added to the tool's
  description, 3 do.
- So every request to the primary model, Claude Haiku 5.5, is sent with
  adaptive thinking at low effort, where it was sent with thinking off at
  medium effort (section 7; D1, section 13). The probe changed the two
  settings together, so the pair is what is shown to work, and neither
  setting by itself.
- The fallback model's settings do not change: the probe did not test it,
  and it called `decline_off_menu` in all five of its production answers
  at `off_menu` in the tenth run. The system prompt, the tools and the
  messages do not change. Neither added sentence is taken: one failed the
  bar, the other did no better than the request as sent, and neither was
  tested together with the settings.
- The three answers are not accepted by name. They are fixed under this
  revision and a new run, as item 15 allows.
The first cost is time before the caller hears an answer. At `off_menu` in
the probe, the median answer took 1.43 seconds with the new settings and
0.69 seconds as sent now; the slowest took 1.84 and 1.02. That is one
situation. Over a whole run the difference is smaller and goes both ways.
Each run from the fifth to the tenth sent the primary model 44 requests
with these settings, as its comparison arm. Their median was between 0.56
and 0.93 seconds, against 0.57 to 0.92 for the production answers of the
same runs: slower in the fifth and sixth runs and faster in the other
four. The slowest of them took 2.65 seconds. The reply deadline is 4
seconds (section 7).
The second cost is a kind of failed answer that thinking off cannot give:
an answer that holds thinking and nothing else. Two of the fifth run's 44
answers with these settings were such answers, and none in the five runs
after it. The caller hears "one moment" and the fallback model answers
(section 7; item 29 (d)).
Twenty of 20 is evidence and not a guarantee. An answer that declines in
its own words stays possible, and stays a finding in every recorded run
(item 29 (f)).
The settings are part of every request to the primary model, so the model
run is made again whole, with the operator's go: the eleventh recorded
model run. The tenth sent 308 requests at an estimated $1.20.
Revision 29 stops the model's own words from being spoken after any change
to the quote, and has the call acknowledge the change itself. The ninth
recorded model run has an answer whose spoken reply narrates, "They said
SUV, so I'll record that now." (revision 28a, section 12 item 27). Told of
it, and asked whether the next revision should have the call confirm every
change itself, the operator answered on 2026-12-22: "yes, accept it and
draft revision 29".
- Since revisions 24 and 25 the reply text of a response is not spoken
  when the response changes the quote and leaves it complete. Now it is not
  spoken after any accepted change (6.3, order of speech). The rule reads
  whether the quote changed, and no word of the reply.
- When the change leaves the quote incomplete, the call session speaks one
  sentence of its own where the reply would have been, built from the
  quote: "Got it, your SUV." Then the lines of the response's proposals and
  the next question follow as before (6.3, the acknowledgement of a
  change). A change that completes the quote is acknowledged as it is now:
  by the add-on question's opening sentence (revision 28) or by the
  read-back.
- The model's input gets a note of that sentence. The system prompt and the
  tools do not change.
- A screen on words such as "they" and "them" was considered and not
  taken. Those words also refer to add-ons in replies that speak to the
  caller ("I'll remove them"), and narration does not always use them.
The cost is every word of the model's own after a change (section 10). In
the ninth run that is eleven of the 80 spoken production replies: three at
`first_turn`, the narrating one among them, and eight at
`corrected_vehicle`, each a form of "Sorry about that, I've changed it to
an SUV. Which package would you like?" The caller who corrects the vehicle
hears "Got it, your SUV." and the package question, and no apology. The
other 69 spoken replies are beside no change and are spoken as before:
answers to price questions, to the open question, to questions about hours
and area, and to "no" at the add-on question. None of those 69 narrates.
Narration there stays possible, and stays graded by reading each run
(section 12 item 17).
The note is new and the model's reply beside a change is no longer in its
input, so the request changes in eighteen of the 22 situations, 252 of the
308 requests of the ninth run (section 12 item 28 (d)). So the model run is
made again whole, with the operator's go: the tenth recorded model run. The
ninth sent 308 requests at an estimated $1.19.
This revision does not address the price that the same answer spoke
unasked. Issue 82 tracks it.
Revision 28a accepts, by name, one answer of the ninth recorded model run,
the run revision 28 required. It changes no behavior of the call: no rule
of section 6, no request, no spoken line and no restriction of section 10.
The operator was told what the answer is and what the caller would hear,
and that accepting it takes a revision of this contract. Asked whether he
accepts it by name so that the acknowledgement of revision 28 can ship, and
whether the next revision should have the call confirm every change itself,
he answered on 2026-12-22: "yes, accept it and draft revision 29".
- The answer is sequence 177, the fallback model at `first_turn`. Its
  spoken reply narrates, and it calls `say_price` for a package the caller
  did not ask about. Section 12 item 27 names the row, says what the caller
  would hear and why no invariant is broken, and pins it.
- The answer is not caused by revision 28. Its request equals the one the
  eighth run recorded (section 12 item 26 (d)), and the code before
  revision 28 speaks the same lines for it.
- The narration is the subject of the next revision, revision 29, which is
  drafted apart from this one: no model reply text is spoken after any
  accepted change, and the call session acknowledges the change itself
  before the next question. This revision does not state that rule and
  does not depend on it. The acceptance holds for the ninth run's files. A
  later run's answers are read on their own.
- Revision 28 left open where in the call the operator heard narration.
  An answer like this one is a possible source. That is not confirmed,
  because the call's speech was not recorded.
Revision 28 makes the call acknowledge the caller's choice before the
add-on question. The operator called the line after row 5g was deployed
and said on 2026-12-21: "after i confirm the detail I want the model
doesn't confirm it just goes straight to the add ons". That is the cost
revision 25 took and section 10 lists. Asked whether the call itself should
confirm the package before the add-on question, he answered on 2026-12-21:
"Yes it should."
- The add-on question now opens with one sentence that says what the quote
  holds: the package, the vehicle class, and any add-on already chosen
  (6.2 rule 2). The call session builds it from the quote, as it builds
  the read-back. No word of it comes from the model, so revision 25 stays
  as it is: the model's reply at that point is still not spoken.
- Only the add-on question gets the sentence. Where a change completes the
  quote and the read-back is next, the read-back already says everything
  the quote holds.
- The note of the add-on question in the model's input says what was
  acknowledged as well as what was offered. The system prompt and the
  tools do not change.
The note changes, so the request changes in each of the eleven situations
whose history holds the add-on question: 154 of the 308 requests of the
eighth run. The other 154 stay equal to it. Because requests change, the
model run is made again whole, with the operator's go: the ninth recorded
model run is the one this revision requires (section 12 item 26 (d)). The
eighth run sent 308 requests at an estimated $1.19. Section 10 gets no new
row, and the row of revision 25 says what is no longer lost.
The same call also raised narration that the operator heard. Where in the
call is not yet known, and this revision does not address it.
Revision 27 fixes the off-menu line where it says something false. The
operator was shown what was left after row 5g and answered on 2026-12-21:
"Let's clean up, and tackle issue 73".
- When one model response holds an accepted `decline_off_menu` and an
  accepted change, the caller hears that the current quote has not changed,
  and then a read-back or a question about a quote that has just changed.
  The note of that line in the model's input says the same. No recorded
  answer does this; it was found in the review of revision 24. The off-menu
  line now has two forms (6.4). A response that changes the quote speaks
  the second, which says nothing about whether the quote changed. A
  response that does not change it speaks the line as before, word for
  word.
- Section 6.4 said that a response with an accepted change beside the
  decline keeps its reply. Since revisions 24 and 25 it does not when the
  change leaves the quote complete (6.3, order of speech), and 6.4 now
  says so.
- The paragraph below on revision 25 said the eighth run's files were not
  yet committed to main. They are on main since row 5g merged, and the
  paragraph says so. The paragraphs on revisions 23 and 24 said the same of
  the sixth and seventh runs. Those files were replaced by the eighth
  run's before row 5g merged, so the paragraphs now say that they were not
  committed to main and where they are.
The first form and its note do not change, and no scripted history of the
run tool holds a decline, so no request changes and no model run is made
for this revision (section 12 item 25 (b)). The operator can still order
one. Section 10 gets no row: this revision restricts nothing.
Revision 26 corrected one sentence of section 12 item 23 (b) and changed
nothing else. Item 23 (b) said of the off-menu probe's files that no test
reads them. The replay tests do not. One test of the probe tool reads them,
to check that the tool rebuilds the requests the probe sent, so the
sentence says that.
Revision 25 fixes what the eighth recorded model run showed. That run is the
one revision 24 required, made for row 5g; its files are on main since row
5g merged (section 12 item 24 (a)). Both fixes of revision 24 held in it. It
showed one thing more, and the operator was asked whether to fix it or to
accept it by name, and answered on 2026-12-20: "Fix the rerun chief".
- Two answers of the fallback model, to a caller who names a package and an
  add-on in one breath, would be heard as "The quote now has a vehicle class
  and a package, so the add-on question will be asked for me. I'll record
  the package and the pet hair removal now." and "Pet hair removal is the
  one add-on they've asked for, so I'll add it along with the full package."
  They came where a change completes the quote and the add-on question is
  the next thing said. Revision 24 stopped reply text where the read-back is
  next and kept it here. The reply text of a response that changes the quote
  and leaves it complete is no longer spoken, whichever of the two is next
  (6.3, order of speech). The primary model wrote no reply text at this
  point in the eighth run, so what a caller hears from it does not change.
  Section 10 gets a row.
The rule is in the call session and reads no word of the model's input. The
system prompt, the tools and the scripted histories are as the eighth run
sent them, so no request changes, and a ninth run would send the same 308
requests. The eighth run's files are therefore the evidence, read again
under the rule (item 24 (b) and (d)), and no model run is made for this
revision. The operator can still order one.
Revision 24 fixes what the seventh recorded model run showed. That run is
the one revision 23 required, made for row 5g; its files were not
committed to main and are in the history of row 5g's pull request (section
12 item 23 (a)). It showed two things, and the
operator was asked whether to fix them, knowing it needs one more model run,
or to accept them, and answered on 2026-12-19: "Fix and rerun".
- At `off_menu` no answer of the primary model called `decline_off_menu`.
  In the fifth and sixth runs every one did. Each answered in its own
  words, in the manner of the rule for questions about hours or place. A
  probe of that one situation, which the operator approved on 2026-12-19
  ("yes, approve the probe"), showed the cause (item 23 (b)): that rule
  ends "do not call decline_off_menu for it", and nothing beside it says an
  off-menu request is different. The system prompt now says so (6.3, "Whose
  phone").
- One answer of the primary model to a caller who drops all three add-ons
  would be heard as "I'll remove them, and the quote will then be read back
  for them." The sentence rule of revision 23 removed the sentence before
  it, which named the caller. This one holds no word a check could key on.
  It came where a change to a complete quote is followed by the read-back.
  The reply text of such a response is no longer spoken (6.3, order of
  speech). Section 10 gets a row.
Every request changes, so the model run is made again whole: the eighth
recorded model run is the one this revision requires (item 23 (e)).
Revision 23 fixes what the sixth recorded model run showed. That run is the
one revision 22 required, made for row 5g; its files were not committed to
main and are in the history of row 5g's pull request (section 12 item
22 (a)). Two answers of the primary model, to a caller
who drops all three add-ons, began "The caller wants to drop all three
add-ons", and the caller would hear it. The same opening was heard at that
situation in the third and the fifth runs. The operator was asked whether to
fix them, knowing it needs one more model run, or to accept them, and
answered on 2026-12-16: "Fix and rerun". The model's input spoke of the
caller as "the caller" throughout, beside the rule never to call them that.
Its prose now speaks of them as "they", and a spoken sentence that names the
caller is removed, as a note is (6.3, "Whose voice the model writes in" and
"Sentences that name the caller"). Section 10 gets a row. The run also
showed a test that did not follow item 5 (k); the test is corrected and the
contract is unchanged there. Every request changes, so the model run is made
again whole: the seventh recorded model run is the one this revision
requires (item 22 (d)).
Revision 22 fixes four things the fifth recorded model run showed. That run
is the one revision 19 required, made for row 5g; its files were not
committed to main (section 12 item 21 (a)). The operator was asked whether
to fix them under a revision, knowing it needs one more model run, and
answered on 2026-12-16: "yes, draft revision 22". The four:
- at `package_chosen` one answer added pet hair removal, which the caller
  never asked for;
- at `open_question` one answer asked which package the caller wanted
  before anything about their vehicle;
- one answer said "The caller wants to drop all three add-ons.";
- every answer of the primary model at `add_on_no` told the caller that
  the quote was complete and would be read back.
The system prompt gets six rules (6.3, "Tool calls, and replies before a line
said for the model"), and section 10 two rows. Item 18 (e) lists the
open-question finding. Item 21 names each finding with what the caller would
hear. It grades the situations of items 19 and 20 by what the call session
does with an answer, not by its exact tool calls, because a call that sets a
part to the value the quote already holds changes nothing (item 21 (c)).
Every request changes, so the model run is made again whole: the sixth
recorded model run is the one this revision requires (item 21 (d)).
Revision 21 changes how a price answer sounds. On the first live call the
caller asked about the add-on prices and heard "I can't give you those costs
myself. Let me look them up." The operator: "It doesn't need to let the
customer know that it needs to look it up". The system prompt no longer
tells the model "You do not know any price". It tells the model that prices
are said for it, in its voice, right after its reply. The model never says it
cannot give a price, does not know one, or has to look one up. It writes no
reply beside `say_price`, or a short lead-in. Asked about several items, or
the add-ons in general, it calls `say_price` for each. The ban on the model
stating any amount is unchanged (6.3, I1, I9). A caller who answers the
add-on question only by asking what add-ons cost has not chosen yet. The
offer stays open, and a short follow-up asks whether they would like to
add any of them (6.2 rule 2). The operator chose this on 2026-12-16 ("add
the follow-up"). It also takes two notes from
the oversight review of revision 19, in 6.7: when the demo statement reaches
callers once the number is published, and the business-name characters whose
played text was not observed. Every request changes; the model run made for
revision 19 serves this revision too (section 12 item 20).
Revision 20 has the call
offer the add-ons once, before the first read-back. The operator, on the
first live call, said "He doesn't mention any of the add-ons at the
beginning of the quote, so I had no idea they were available"; he learned
of them only from "with no add-ons" in the read-back. When the quote first
becomes complete, an add-on question takes the read-back's place. It names
each add-on the quote does not hold. The read-back waits for the caller's
answer (6.1, 6.2 rule 2, 6.3). The system prompt tells the model that the
question is asked for it. Every request changes; the model run made for
revision 19 serves this revision too (section 12 item 19).
Revision 19 gives the call a business. The operator decided on 2026-12-16 that the call should
sound like a real business's own after-hours line, not a generic demo. The
business is Curbside Shine Mobile Detailing, an invented name, and the menu
file holds it (section 3). The opening line names the business, says it is
closed right now, says the agent is its automated after-hours assistant and
can give a quote, and asks how it can help (6.7). The statement that the
prices are samples leaves the opening line and goes into the text message
(6.5; D3 and D6 in section 13). The system prompt says whose phone the model
answers, and that it knows nothing about the business beyond the menu and
its instructions. Asked about anything else, such as hours or where the
business works, it states no such fact (6.3). Every request changes, so the
model run is made again whole (section 12 item 18). Two things are left to a
later revision, which adds the appointment request and turns the hand-off
into a callback request after hours. The opening line does not offer an
appointment request, because the call cannot offer one before it exists. The
lines that offer a person (6.2a, 6.4, 6.6) are unchanged, because they
change with the hand-off.
Revision 18 accepted, by name, the one narrating answer of the fourth
recorded model run, made for slice 5f, and pinned the spoken production
replies to the list that was read (section 12 item 17 (e)).
Revision 17 gave the model one voice, the one the caller hears: the system
prompt tells it so, and every note that reports speech to the caller names
the model as the speaker (6.3, section 12 item 17).
Revision 16 fixed the model host in code, refused to start with
`ANTHROPIC_CUSTOM_HEADERS` set, and held the model client library's logs to
warnings with its tracing off (sections 7, 10, 11 and 12 item 16).
Revision 15 put the current quote in the model's input before each caller
turn, had the read-back note name what was read, and added the
change-of-mind situations of section 12 item 15 (6.3, sections 10 and 12).
Below, the first recorded model run is the one revision 13 cites, the second
is the one made for slice 5d, and the third is the one revision 15 required,
made for slice 5e. The fourth is the one revision 17 required, made for
slice 5f, and the files committed are the fourth run's.
Revision 14 owed the next question also when spoken reply text asks nothing,
and named the recorded run each fact comes from (6.3, 6.4, section 10,
section 12 item 5).
Revision 13 made text in parentheses in a model reply a note that is never
spoken, dropped the reply of a decline-only response, had the call session
ask the next question when no reply text is spoken, and started the silence
clock for a response that leaves nothing to speak (6.3, 6.4, section 7).
Revision 12 made the model API key and the two models startup configuration
(section 7, section 13 D1).
Revision 11 returned an outcome with no recorded name to the model as one
fixed line (6.3, 6.4) and added its evidence (section 12 item 5 (h)).
Revision 10 recorded the proposal in its outcome (6.3), the model request
lifetime and exactly one server instance (section 8), a request body cap
(section 7), operator decisions D4 and D5 (section 13), and the evidence for
each (section 12 items 5, 6 and 8).
Revision 9 added section 6.2c (the messages
on the socket: the `setup` message, which messages reach the call session,
how speech and the hand-off are sent, and what a failed send does) and its
evidence, section 12 item 14. The Twilio edge (build sheet slice 6) needs
these answers and no earlier revision gives them. It also records operator
decision D3, made on 2026-12-10, in section 13. Nothing else changes.
Revision 8 recorded operator decisions D6 (the opening line, 6.7) and D1 (the
model and its fallback, section 7 and section 13).
Revision 7 changed section 6.3 (the model view, price questions and the
backstop) and section 12 item 5.
Revision 6 changed the model-failure row of section 7, the deferred-event
rule of section 8 and section 12 item 6: a stamp that names the model
request, and a value for the reply deadline.
Revision 5 changed 6.2 rules 2 and 3 and section 12 items 4 and 6: two
conditions on when the read-back is sent, and what closes a caller utterance
that never ends. Revision 4 was accepted at `d24f48a`.
Revision 3 was accepted at `ebde699`. Revision 4 is the amendment that 6.2
and section 12 item 12 required after the Conversation Relay trace.
Revision 2 answered oversight review of `0a1d90a` (R1 to R10 and three notes).
Revision 3 answers the delta review of `b859c25` (F1, F2).
Accepting this revision is the operator's decision. If implementation
reveals a missing decision, this file is amended and recommitted before the
behavior is coded.

**Trace citations.** A citation such as (run 2, 22 to 31) names a file in
`docs/traces/` and the `seq` numbers of records in it: run 1 is
`run1-20261210T031639Z-report-input-any.jsonl`, run 2 is
`run2-20261210T032132Z-twilio-default.jsonl`, run 3 is
`run3-20261210T034432Z-ignore-backchannel.jsonl`. Only those committed files
are evidence. "Not observed" means no record in them shows the case.

## 1. Purpose and scope

A caller dials a Twilio phone number and gets a price quote for mobile auto
detailing by talking to a voice agent. The caller can change any answer at any
time. After the caller confirms the quote and agrees to a text, they receive
the quote by text message.

The agent answers as a detailing business's automated after-hours
assistant, while the business is closed. The business named in the menu file
of this repository, Curbside Shine Mobile Detailing, is invented (section 3).

Built for the Twilio Voice AI Hackathon, Track 1. Speech-to-text and
text-to-speech are done by Twilio Conversation Relay. This contract covers the
server behind it.

In scope (V1): one inbound call, one vehicle, one quote, an SMS of the
confirmed quote, and a spoken end to a call the agent cannot finish
(6.6). Since revision 32 no call is passed to a person and no person is
offered.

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

- `business_name`: the name of the business whose phone the agent answers.
  It is spoken in the opening line (6.7) and given to the model in the system
  prompt (6.3). Sample: `Curbside Shine Mobile Detailing`. It belongs in
  this file with the business's prices and items. The words of the opening
  line, which say that the agent is automated, stay in the contract (6.7).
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
- `add_on_offers[package]` (revision 33): for every package, the list of
  add-on ids the add-on question offers with that package, in the order
  they are named (6.2 rule 2). A list may be empty: no add-on question
  is asked for that package. The lists decide what is offered and
  nothing else: an add-on that is on no list is still priced and added
  when the caller asks for it. Sample: `exterior` offers `clay_wax`,
  `headlight_restoration`, `engine_bay`; `interior` offers `pet_hair`,
  `odor_treatment`; `full` offers `pet_hair`, `clay_wax`,
  `odor_treatment`. The lists are the business's choice, as the prices
  are, and the model never sees them.
- `package_question` (revision 34), optional: the words of the package
  question (6.3, the next question). When the menu holds none, the
  question names each package by its label, as before. Sample: "Are you
  looking to have the inside cleaned, the outside, or both?" The model
  matches the answer to a package with the descriptions it already
  reads. It is the business's wording, as the labels are.
- Since revision 34 an add-on's `description` is also spoken: it opens
  the add-on price line for that add-on (6.3). So the sample add-on
  descriptions are written as sentences a caller can hear, and each
  ends with a full stop. Sample, for `clay_wax`: "Our clay bar
  treatment comes with a hand wax. It lifts embedded grit out of the
  paint and leaves it smooth and protected." A package's or a vehicle
  class's description is still only read by the model.
- `menu_version`: a hash of the parsed menu in a canonical form. It does not
  change with key order, whitespace or character escapes in the file. It does
  change with list order, because list order sets the order of quote lines.

All ids, labels, descriptions and prices in this repository are invented
samples. They are not any real business's rates. The business name is
invented too, and is not the name of a real business.

Validation at startup:

- `business_name` is one printable line of 1 to 60 characters whose first
  and last character is not a space, and it is not money-shaped (the
  predicate in 6.3). It is spoken to every caller, texted (6.5) and read by
  the model, so a price written into it would bypass I1 and I9;
- ids are unique across the whole menu and match `^[a-z][a-z0-9_]{0,31}$`;
- `vehicle_classes` and `packages` each hold at least one item, because no
  quote can exist without one of each. `add_ons` may be empty;
- every `label` is one printable line of 1 to 40 characters; every
  `description` is one printable line of 1 to 200 characters; the first and
  last character of each is not a space;
- no `label` or `description` is money-shaped (the predicate in 6.3). Labels
  reach the SMS and descriptions reach the model, so a price written into
  either would bypass I4 and I9;
- `package_question`, when present, is one printable line of 1 to 160
  characters whose first and last character is not a space, it ends
  with a question mark, and it is not money-shaped. Digits are allowed:
  a mismatch in a question that is not a read-back changes nothing in
  the call (6.3, the caller's name for the vehicle), and the money test
  is the one that guards prices;
- every add-on's `description` ends with a full stop (revision 34). It
  is spoken as a sentence in front of another, and a line's sentences
  are joined as the traces show them reported (6.2a). A package's or a
  vehicle class's description is not spoken, so nothing is added for
  those;
- every price is an integer in `1..10_000_000`;
- no extra keys anywhere;
- both price maps are total over their id lists;
- `add_on_offers` has exactly one key for each package id; each value
  is a list of add-on ids of this menu with no id twice. A missing
  package, a key that is not a package, an id that is not an add-on, or
  a repeat is a startup failure.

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
| `HANDOFF` | The agent cannot go on and the call is ending with a closing line (6.6). The name is kept from before revision 32; the call is passed to no one |
| `ENDED` | Terminal |

Further per-call fields: `pending_read_back` (a version or none),
`sms_consent` (`unknown`, `granted`, `declined`; starts `unknown`),
`add_on_offer` (`open`, `asked`, `settled`; starts `open`; 6.2 rule 2),
and, since revision 33, `price_line` (`open`, `asked`, `settled`; starts
`open`; 6.2 rule 2), `add_on_price_question` (a list of add-on ids,
empty when no add-on price line is unanswered; 6.3), `priced` (the
set of add-on ids whose price has been spoken; 6.3), `held` (true
after a reply of the model's that asked the caller something; 6.3) and
`quote_asked` (true while the last question the caller heard is the
quote's own: the read-back's or the confirm question; starts false;
6.3, "A yes to another question").

### 6.2 Transitions

1. An accepted change that increments `version` moves the call to
   `COLLECTING` from any of `COLLECTING`, `READ_BACK`, `CONFIRMED`, and clears
   `pending_read_back`. This is the rule that cancels a confirmation.
2. When all of these hold, the call session speaks the read-back for the
   current version (6.3) as one stretch of speech and sets
   `pending_read_back` to that version when the last read-back token has been
   sent to Twilio:

   - the selection is complete and the state is `COLLECTING`;
   - `pending_read_back` is none;
   - no stretch of agent speech is in progress (6.2a);
   - no model result is due. One is due from a final `prompt` until the
     model result for that turn has been applied, the model-failure row of
     section 7 has ended the wait, or an `interrupt` has abandoned the
     request (section 7);
   - no caller utterance is open. One is open from a partial `prompt` or an
     `interrupt` until the final `prompt` that ends it, or until it is closed
     by silence as below;
   - `add_on_offer` is `settled`;
   - `add_on_price_question` is empty and `held` is false (revision 33;
     6.3, the add-on price line and a yes to another question).

   **Before the first read-back** (revisions 20 and 33). When every
   condition above holds except that `add_on_offer` is `open`, the call
   session reads the add-ons it would offer: those in `add_on_offers`
   for the selection's package (section 3) that the selection does not
   hold, in that list's order.
   - If there are none, `add_on_offer` and `price_line` become `settled`
     and the read-back is spoken. The read-back says every amount and
     asks, so no price line comes before it.
   - If there are some and `price_line` is `open`, the call session
     speaks the price line, below. `price_line` becomes `asked` when its
     last token has been sent to Twilio.
   - If there are some and `price_line` is `settled`, the call session
     speaks the add-on question, below. `add_on_offer` becomes `asked`
     when its last token has been sent to Twilio.
   None of the three is spoken while `held` is true (6.3).
   So the order is: the price line, the caller's answer, the add-on
   question, the caller's answer, the read-back. Each is one stretch of
   speech in the read-back's place.

   **The price line** (revision 33). A template (6.3). It says "Got it.",
   then what the quote costs: the package for the vehicle class with the
   base amount; then each add-on the selection holds with its amount, in
   menu order; then, when add-ons are held, the total so far; then "How
   does that sound?" Every amount is `amount_words` of `quote` output for
   the selection, read when the line is sent. With the sample menu: "Got
   it. The exterior detail for your SUV is seventy five dollars. How
   does that sound?" and, with an add-on held, "Got it. The full detail
   for your SUV is one hundred seventy dollars. Pet hair removal is
   forty dollars. That's two hundred ten dollars so far. How does that
   sound?" It names by menu label everything the quote holds, so it is
   also the acknowledgement that revision 28 put at the start of the
   add-on question, which no longer has one.

   The price line is not a gate. `asked` becomes `settled` when the
   caller has answered, by the same three events that settle the add-on
   question, below. Nothing the caller says is required: a "yes", a
   question, an objection and a change all move the call on.
   - A response that changes the vehicle class or the package while
     `add_on_offer` is `open` puts `price_line` back to `open`, from
     `asked` or `settled`, so the caller hears the price of what the
     quote now holds before any add-on is offered. Once `add_on_offer`
     is `asked` or `settled` nothing reopens it: the read-back says the
     amounts.
   - With the selection complete before a response is applied, a
     response that holds an `add_add_on`, accepted or held back (6.3),
     or an accepted `say_price` for an add-on, settles `add_on_offer`
     too, from `open` or `asked`. The caller has shown which add-on they
     want, so they are not asked the add-on question; the read-back
     still lets them change. An add-on named before the selection is
     complete, or in the response that completes it, settles nothing:
     the price line then states it with its amount, and the add-on
     question offers the rest.

   **The add-on question.** A template since revision 33, because it
   states the total. It names by menu label, in the order of
   `add_on_offers`, each add-on it offers, and asks whether the caller
   wants to hear about any of them or keep the quote at its total so
   far. With the sample menu: "We also have a few extras that go with
   the exterior detail: clay bar and wax, headlight restoration, and
   engine bay cleaning. Would you like to hear about any of those, or
   keep it at seventy five dollars?" With one add-on to offer it says
   "one extra" and "hear about that". The total is `amount_words` of the
   `quote` total for the selection, read when the question is sent. It
   names no price of an add-on: those are said by the add-on price line
   (6.3) when the caller picks one.

   The notes of the price line and of the add-on question in the model's
   input (6.3, whose voice) say, in the model's voice, what was said: for
   the price line, that it told them what their quote costs so far,
   naming the vehicle class, the package and the add-ons held, each by
   its menu id and its label, and asked how that sounds; for the add-on
   question, which add-ons it named and that it asked whether they want
   to hear about any or keep the quote as it is. Neither note holds an
   amount.

   `asked` becomes `settled`, for `price_line` and for `add_on_offer`
   alike, when the caller has answered. That is the first of these:
   - the model result has been applied for a final `prompt` that arrived
     after the line was sent, or the wait for that result has ended as
     in the fourth condition above;
   - an utterance with caller activity after the line was sent is
     closed by silence, as below;
   - the first silence interval of section 7 after the speech end of the
     line passes with no caller activity. Section 7's silence rows are
     built in slice 10. Until then, a caller who says nothing after
     either line hears nothing more.

   Revision 21's price-only answer is retired. It kept the offer `asked`
   while the caller heard add-on prices, and spoke a follow-up. A price
   question about an add-on, with the quote complete, is now answered by
   the add-on price line (6.3), which asks its own question and holds
   the read-back back itself. Every model result settles the offer.

   `settled` lasts for the rest of the call, for both fields, with the
   one way back to `open` that the price line has, above. A later change
   that leaves the selection complete again gets its read-back with no
   second price line and no second add-on question.

   **An utterance that never gets a final `prompt`.** While a caller
   utterance is open, each caller activity sets a timer for the first silence
   interval of section 7, stamped with its activity number (section 8). If
   the interval passes with no further caller activity, the utterance is
   closed. The call then continues as when the first interval after a speech
   end passes: the read-back is spoken if this rule makes it due, otherwise
   the first re-prompt of section 7; silence intervals then run from the end
   of that speech. The closed utterance also ends there for rule 5: its
   activity does not make a later utterance not eligible. No silence timer
   runs while a model result is due and no utterance is open, so a caller
   waiting on the model is not re-prompted.

   The last two keep the read-back from being spoken over a turn the caller
   is still taking, or before the change they asked for has been applied.
3. An `interrupt` message from Conversation Relay while `pending_read_back` is
   set clears it. The state stays `COLLECTING`. The caller's interruption has
   been handled when the model result for the turn it began has been applied
   (or the wait for it has ended, as in rule 2); rule 2 then speaks the
   read-back again if it is still due. A
   read-back that fails by mismatch or watchdog (6.2a) also clears
   `pending_read_back`, at the end of that stretch.
4. The state becomes `READ_BACK(v)`, and `pending_read_back` is cleared, when
   both of these have arrived while the read-back of `v` is the stretch in
   progress (6.2a), in either order, and `v` is still the current version:

   - the text Twilio reports as played covers the whole read-back;
   - an `agentSpeaking` `off` message.

   Because only one stretch is in progress at a time and the read-back is
   not sent until the stretch before it has ended, neither message can belong
   to earlier speech.

   This is the only way to reach `READ_BACK`. The moment both have arrived is
   the read-back's **speech end**.

   An `interrupt` that arrives after the speech end, before the call session
   has sent any further speech, refers to the read-back. It moves the state
   back to `COLLECTING`, and rule 2 speaks the read-back again. This case was
   not observed: in every interruption in the traces the played text was
   incomplete, so rule 4 had not fired. The rule is the fail-closed default.
5. A confirmation is accepted only when all of these hold. Any other
   confirmation is rejected and changes nothing.

   - The state is `READ_BACK(v)`, the confirmation names version `v`, and `v`
     equals the current `version`.
   - Since revision 33: `quote_asked` is true, `held` is false and
     `add_on_price_question` is empty, each read as the response begins
     to be applied (6.3, "A yes to another question"). The last
     question the caller heard is then the quote's own.
   - Since revision 33: no proposal of the same response, before or
     after the `confirm`, causes the add-on price line (6.3): a
     `say_price` of an add-on the quote does not hold, or an
     `add_add_on` that is held back. "Yes, and how much is clay bar?"
     is a caller still deciding. The add-on price line is spoken, the
     state goes to `COLLECTING` as 6.3 says, no snapshot is taken, and
     the read-back follows their answer. One line asks a question, not
     two.
   - Since revision 34: no proposal of the same response is a
     `did_you_mean` whose line is spoken (6.3). That line asks another
     question after the `confirm`, so the yes that came with it is not
     a yes to the quote.
   - The utterance it came from is **eligible**. An utterance is the caller
     activity between the previous final `prompt` (or the start of the call)
     and its own final `prompt`, or the point at which it is closed by
     silence with no final `prompt` (rule 2). It is eligible when every caller-activity
     message in it (a `clientSpeaking` `on`, a partial `prompt`, a `dtmf`)
     arrived after the speech end of the read-back of `v`, and, since
     revision 33, after the speech end at which `quote_asked` last went
     from false to true, when that is later (6.3). A confirm question
     spoken while `quote_asked` is already true does not move that
     point: a caller who heard the whole quote and says yes over a
     repeated confirm question has answered the quote.

   This rejects speech that Twilio reported before the quote had been played.
   It cannot reject a word that Twilio held back during the read-back and
   delivered, with all its messages, after the speech end. See 6.2b.

6. On `CONFIRMED(v)` the call session takes an immutable **snapshot**:
   `{call_sid, version, selection, lines, total_cents, menu_version}`.
7. A call the agent cannot go on with (6.6: `cannot_understand`,
   `agent_unavailable`, `read_back_failed`) moves from any non-terminal
   state to `HANDOFF`. Since revision 32 a caller's request for a person
   (`caller_asked`) changes no state (6.6).
8. A caller hang-up or a closed connection moves any state to `ENDED`.

**What the trace showed.** Revision 3 built rules 3 and 4 on a timing proxy
because the docs pages read then described no message for the end of agent
speech. With `events` set to `speaker-events tokens-played` such messages
exist:

- `info` messages named `agentSpeaking` and `clientSpeaking`, each with the
  value `on` or `off`, and `info` messages named `tokensPlayed` whose value is
  text that was played (run 2, 22 to 34).
- For speech the caller did not interrupt, the `tokensPlayed` values joined
  together equal the text sent, in all 18 such stretches: 13 replies (run 1
  at 21, 93, 115, 154; run 2 at 22, 151, 178; run 3 at 23, 61, 129, 166, 186,
  207; each number is the reply's `agentSpeaking` `on`) and the greeting of
  each of the five calls. The last `tokensPlayed` arrives first and `agentSpeaking`
  `off` directly after it (run 2, 30 and 31).
- For an interrupted reply, in all 18 interruptions, the order is: caller
  activity (`clientSpeaking` `on`, or a `dtmf` at run 1, 252), then
  `agentSpeaking` `off`, then at most one more `tokensPlayed`, then
  `interrupt`, then the caller's final `prompt` (run 2, 63 to 69). The
  `interrupt` arrived 2.0 to 3.2 milliseconds after `agentSpeaking` `off`.
  The played text is incomplete. With whitespace removed it is the start of
  the text sent, and it equals the `interrupt` message's
  `utteranceUntilInterrupt`. Without removing whitespace the comparison
  fails in places, because a cut-off segment can lose its leading space (run
  2, 82).
- So both things revision 3 assumed about `interrupt` hold wherever they were
  tested: it arrived before the final `prompt` in all 18 interruptions, and
  it did not arrive in any of the 18 uninterrupted stretches.
- When the caller hangs up during agent speech there is no `agentSpeaking`
  `off` and no `interrupt`; the connection closes (run 1, 47 to 52).

**What the trace did not show.**

- Section 12 item 12(d) of revision 3: a caller speaking after the last token
  was sent and before audio started. No caller activity falls in that gap in
  any run; the gap was 204 to 259 milliseconds over 32 replies. The rules no
  longer depend on it: a read-back is promoted only on complete played text,
  and speech that cuts the audio off leaves the played text incomplete.
- An `interrupt` after complete playback (rule 4, second paragraph).
- New text sent while earlier text was still playing. The tool only sent a
  reply after the previous speech had ended or been interrupted. 6.2a is
  written so that the call session never does this either.
- Any amount written in digits or with a currency symbol. The tool's replies
  spelled amounts out as words (6.3).
- A caller acknowledgement that Twilio filtered during a reply and delivered
  afterwards. See 6.2b.

### 6.2a Agent speech: the ledger and the speech end

Rule 4 and silence handling (7) both need to know what the caller has heard
and when the agent stopped speaking. One mechanism serves both. It replaces
the timing estimate of revision 3, which is removed: there is no
`playback_start_allowance` and no `per_character_duration`.

- **Stretch in progress.** A stretch of speech is the text of one utterance
  sent to Twilio. It is in progress from its first token being sent until
  its end, defined below. The opening line (6.7) is a stretch in progress
  from the moment the call connects. At most one stretch is in progress:
  the call session sends speech only when none is. Text that becomes ready
  meanwhile waits. Twilio's behavior when text is sent over playing speech
  was not observed, so the call session does not rely on it.
- **Ledger.** For the stretch in progress the call session keeps the text
  that has not yet been reported played. The opening line is entered from
  the same value the server put in the TwiML, because Twilio reports it as
  played like any other speech (run 2, 7 to 10).
- **Played text.** Each `tokensPlayed` value removes that text from the front
  of the ledger. The comparison ignores whitespace. A stretch is **played in
  full** when all of its text has been removed this way. An empty ledger is
  not the end of the stretch: the last `tokensPlayed` arrives before
  `agentSpeaking` `off` (run 2, 30 and 31).
- **Mismatch.** If a `tokensPlayed` value is not the start of the ledger's
  text, the ledger can no longer say what was heard. The stretch is marked
  not played in full for good, the event is logged, and later `tokensPlayed`
  values for it are ignored. The stretch stays in progress; speech may still
  be playing.
- **End of a stretch.** A stretch ends at the first of:
  - its `agentSpeaking` `off`, once it has been played in full or marked
    mismatched. For a stretch played in full this is the **speech end** of
    6.2 rule 4; an `off` that arrives before the last `tokensPlayed` does not
    end it, and the stretch then ends when that last value arrives;
  - an `interrupt`: Twilio stopped the speech and the rest was not heard;
  - its watchdog.
- **Watchdog.** If a stretch has not ended within `speech_watchdog` of its
  last token being sent, it is marked not played in full and ends at that
  moment, which also counts as its end for the silence clock. `speech_watchdog` is
  configuration: 5 seconds plus 100 milliseconds for each character sent. The
  247-character reply in the traces took 12.4 to 12.6 seconds from
  `agentSpeaking` `on` to `off` in all 11 uninterrupted plays, about 50
  milliseconds a character, so the default is about twice the observed
  length. It only bounds a wait; it never promotes a read-back.
- **A read-back that is not played in full without an interrupt** (a
  mismatch or the watchdog) has failed. When that stretch ends,
  `pending_read_back` is cleared, the state stays `COLLECTING`, and rule 2
  speaks the read-back again. If that happens twice
  in a row for the same version, the caller hears the trouble line, a fixed
  line saying the line is having trouble and asking them to call again, and
  the call ends with reason `read_back_failed` (6.6). Until revision 32 the
  line said a person would help; no person can be reached, so it no longer
  says so. The reason is set only by the call
  session. Read-backs the caller interrupted do not count toward the two;
  the 10-minute call cap bounds those.
- The silence clock (7) starts at the end of the agent's last stretch of
  speech. It never starts at token send.

### 6.2b Conversation Relay settings

The generated `<ConversationRelay>` element sets exactly these attributes,
besides `url` and the opening line, and a test asserts the generated TwiML.
They are the settings of run 3 (run 3, 0). Changing any of them, or setting
another attribute, requires a new trace and a review of this section first.

| Attribute | Value |
|---|---|
| `language` | `en-US` |
| `partialPrompts` | `true` |
| `includeInPrompt` | `turn-state` |
| `dtmfDetection` | `true` |
| `events` | `speaker-events tokens-played config-updated` |
| `ignoreBackchannel` | `true` |

Twilio reported these effective session settings in that run (run 3, 4 and
76), with nothing else set: `interruptible` `true`, `preemptible` `false`,
`reportInputDuringAgentSpeech` `none`, `echoPromptFiltering` `false`,
`speechTimeout` `auto`, `eotThreshold` `0.8`, `turnMinSilence` `300`. The
traces do not show `interruptSensitivity`; it is not among the reported
settings. They do not show the voice, the speech-to-text model or the
providers either: those values are hidden in the committed files. All of
these are left at Twilio's defaults.

**`ignoreBackchannel`.** The operator chose `true`. With `false`, every short
acknowledgement the caller made during a reply interrupted it: seven of
seven across runs 1 and 2 ("Yeah." at run 1, 184 and 201 and run 2, 84;
"Okay." at run 1, 216 and run 2, 132; "Uh-huh." at run 2, 100 and 116), and
under rule 3 each would restart the read-back. Twilio's documentation says
`true` keeps "yeah", "uh-huh" and "okay" from interrupting while the agent
speaks. What run 3 shows with `true`:

- the setting is reported as `true` (run 3, 4 and 76);
- ordinary speech still interrupts ("Full detail." at run 3, 47 to 53;
  "Hello?" at 100 to 105 and 116 to 121);
- "Yes." said after the speech end is delivered (run 3, 176 to 178 and 196
  to 199);
- no "yeah", "uh-huh" or "okay" appears anywhere in the file. The reply at
  run 3, 23 to 32 has no caller activity during it. The operator's account
  is that he said "yes" or "yeah" during a reply and it did not interrupt.
  The file cannot tell a filtered word from silence, so that is his account
  and not a trace fact;
- a `clientSpeaking` `on` and `off` with no `prompt` at all, 0.41 seconds
  after a speech end (run 3, 32 to 34). So caller speech can be detected and
  never arrive as words, right where a quick "yes" would land.

**What depends on the filter, and what does not.** Rules 3 and 4 do not: an
acknowledgement during the read-back that interrupts it clears the read-back
under rule 3, and one that is dropped changes nothing. Rule 5 does. Twilio's
documentation says the phrases are filtered out; it does not say whether a
filtered word is dropped or delivered later. If Twilio delivered one as an
ordinary utterance after the speech end, rule 5 would find it eligible, and
a "yeah" spoken halfway through the quote could confirm it. So with
`ignoreBackchannel` `true`, I3 depends on Twilio not delivering a filtered
word as a later `prompt`. That was not observed either way: run 3 has no
such word in it. Arrival order cannot settle it, because in the traces a
one-word answer's `clientSpeaking` `on` arrives with its final `prompt` (run
3, 176 to 178) and not when the caller began speaking.

It is settled by the live proof (section 12 item 11): a clear acknowledgement
in the middle of the read-back, judged on the recorded messages. If any
`prompt` carrying that word is delivered, the setting returns to `false` by
amendment before the agent is used, and acknowledgements then interrupt the
read-back as in runs 1 and 2. If the `events` messages stopped arriving, no
read-back would be promoted and the call would hand off (6.2a).

**An answer that never arrives.** Because detected speech can produce no
`prompt`, `clientSpeaking` messages do not count as caller activity for the
silence clock (8). A caller whose "yes" was lost hears the re-prompt of
section 7, which in `READ_BACK` asks the confirmation question again.

### 6.2c Messages on the socket

The WebSocket carries JSON text messages both ways. This section says which
of them reach the call session and in what form. The field names and types
are the ones in the committed traces.

**The `setup` message.**

- A call's state is created by the first message on the socket, which must
  be a `setup` whose `callSid` is a non-empty string. The state is keyed by
  that `callSid` (8).
- If the first message is anything else, or a `setup` without such a
  `callSid`, the server logs it and closes the socket. Without a `callSid`
  there is no call state, so nothing could answer the caller; closing ends
  the `<Connect>` instead of leaving the caller in silence.
- A later `setup` on the same socket is malformed (below).
- A valid `setup` on a new socket whose `callSid` already has state (any
  state not yet removed under section 8, including a call that has ended
  and still has a decided text message being sent) is logged and that new
  socket is closed. The existing call and its socket are unchanged: no
  event reaches its call session, and closing the rejected socket reaches
  no call session. Without this, two sockets would feed one call session,
  or the first call's timers and any decided text message would be
  orphaned, and the close rule below would let either socket end the call.
- The other `setup` fields are not used here. The caller's number for the
  text message is read from `from` in 6.5.

**Messages from Twilio after `setup`.**

| Message | Required fields | Reaches the call session as |
|---|---|---|
| `prompt` | `voicePrompt` a string, `last` a boolean | a final prompt when `last` is true, else a partial prompt (6.2) |
| `interrupt` | none used | an interrupt |
| `dtmf` | `digit` a string | a key press (caller activity, 8) |
| `info` named `clientSpeaking`, value `on` | | caller speech detected (6.2 rule 5) |
| `info` named `agentSpeaking`, value `off` | | the agent-speaking-off of 6.2a |
| `info` named `tokensPlayed` | `value` a string | played text (6.2a) |
| `info` named `clientSpeaking` `off`, `agentSpeaking` `on`, or `configUpdated` | | nothing; known and not used |
| `error` | | nothing; logged with its `description` when that is a string (7) |

Anything else is **malformed** and handled by the section 7 row: ignored,
logged, state unchanged. That covers a frame that is not a JSON object, a
missing `type`, an unknown `type` or `info` name, a required field that is
missing or of another type (a `tokensPlayed` whose value is not a string, a
`last` that is the string `"true"`), and an `on`/`off` value that is neither.
A malformed message is logged by the reason only, with its `type` when that
is one of the types in the table, never its content, because it may hold
caller speech (11). An unknown `type` is logged as "unknown type" without
its value.

**Messages to Twilio.**

- Each piece of speech the call session sends is one `text` message: `token`
  is the whole text and `last` is `true`. The traces sent replies as several
  tokens; the ledger of 6.2a works on the text of a stretch either way, and
  with one message the first and last token are sent together, so the
  watchdog runs from that send.
- A hand-off is one `end` message whose `handoffData` is a JSON object, as a
  string, with `reason` set to the reason code (6.6). This is the form the
  traces used.
- Messages are written to the socket in the order the call session produced
  them.

**Sends that fail, and the close.**

- The effects of one event are carried out in order, and a send that fails
  does not stop the ones after it: a timer set by the same event is still
  set. A message for a socket that has closed is dropped and logged.
- When a call's own socket closes (the one whose `setup` created the call's
  state), for any reason, the call session gets the closed connection of
  6.2 rule 8, and the call's state is removed as section 8 says. A socket
  that never created state, because its first message was not a valid
  `setup` or its `callSid` already had state, reaches no call session when
  it closes.

### 6.3 Who speaks about money

**Templates.** Every utterance that contains a price is produced by the call
session from a fixed template filled with `quote` or `item_price` output. This
covers the read-back and answers to "how much is X".

**Spoken amounts.** In speech an amount is written out in words: "three
hundred forty dollars", never "$340". One function, `amount_words(cents)`,
produces the words from an integer number of cents, and templates use nothing
else for an amount. The reason is evidence: the traces show Twilio reporting
played text only for amounts spelled out in words, and rule 4 compares played
text with sent text. `amount_words` speaks money, so it falls under I1 and
has its own settling evidence (section 12 item 2). Amounts in an SMS are
unaffected and stay in digits.

**The model view.** The model adapter's input is built from typed call events,
not from a transcript of what was spoken. The events are: caller speech (text
from Twilio), the current quote, model reply text that was forwarded, proposal
outcomes, and markers for fixed lines. A templated money utterance appears
only as a marker such as `quote_read(version, selection)` or
`price_spoken(item, vehicle_class)`. No event
type has a field that holds an amount, and the menu the model sees is ids,
labels and descriptions with no price maps. There is nothing to redact,
because text containing a system-produced price is never constructed for the
model.

The call session records these events, in the order it handles them:

- caller speech: the text of each final `prompt`, with its turn number. The
  words of a turn that was later abandoned stay recorded (section 7);
- current quote: the selection as the quote form holds it, recorded just
  before each caller speech event: the vehicle class id or none, the package
  id or none, and the add-on ids. It holds no version and no amount (below);
- model reply: the reply text that was sent to Twilio, after notes are
  removed and after the backstop, both below. Notes, text the backstop held
  back, and reply text that an off-menu decline replaced (order of speech,
  below) are not recorded;
- proposal outcome: the turn, the proposal's place in the response, the
  proposal itself, whether it was accepted, and a reason taken from a fixed
  list written in the code. A reason is never built from menu data or from
  prices. The proposal is its name from 6.4 and its arguments, each recorded
  only as a value from a closed set: a menu id, a version number, `true` or
  `false`, or a hand-off reason from the model's enum. An argument outside
  those sets (an id not in the menu, a value of the wrong type) is recorded as
  absent. A proposal whose name is not one of 6.4's is recorded with no name
  and no arguments. So no free text from the model reaches the view through a
  proposal, and no recorded argument can hold an amount. The model adapter
  returns each recorded outcome to the model as the result of that proposal:
  an accepted one as accepted, a rejected one as a tool error with its reason
  (6.4). An outcome with no recorded name is the one exception, because no
  tool call can be shown for a proposal whose name is not held: it is returned
  as no tool call and one fixed line in the model's next input, after the tool
  results of that input, saying that a call in its last reply named no tool it
  has and was rejected, with the reason. Every tool call shown to the model
  has its result;
- a marker for each fixed line, naming which line, recorded when the line is
  sent to Twilio. The neutral line of the backstop is one of these;
- `quote_read(version, selection)` when a read-back is sent: the version read
  and the selection it states, by the same ids as the current quote, and
  `price_spoken(item, vehicle_class)` when a price answer is sent.

An event is recorded when its speech is sent, not when it is reported played.
The view therefore says what the agent tried to say. Whether the caller heard
a read-back is decided by 6.2 and is not read from the view.

**The current quote.** The model is shown what the quote holds on every turn,
so it does not have to work the quote out from its own earlier tool calls.
That matters most when the caller changes their mind. To act on "drop
everything except the pet hair" the model needs the add-ons on the quote, and
after "no, I meant the truck" it needs what the caller just heard.

- The call session records the current quote just before each caller speech
  event, from the quote form's selection at that moment. The request for that
  turn is made at once from this view. Nothing changes the selection while
  the request is out, because only the response to it applies proposals.
- In the model's input the current quote is a note in the user message of
  its turn. It comes after that message's tool results and other notes, right
  before the caller's words. It names each part by its menu id and its label.
  A vehicle class or package that is not set is shown as not set, no add-ons
  as none, and add-ons are in menu order.
- The system prompt tells the model that the note just before the caller's
  words says what the quote holds now, and that only its tool calls change
  the quote. The system prompt is the same for every call on one menu.
- Each current quote stays where it was recorded, so a later request's
  messages begin with the earlier request's messages unchanged. The adapter
  caches the system prompt and tools, which are the same for every call on
  one menu, and the conversation, which only grows. The current quote is not
  in the system prompt, and neither cache is broken by it.
- It holds no version. The version the model may confirm is the one a
  read-back note names (6.2 rule 5). A second version number in the input
  would invite a confirmation of a version the caller has not heard.
- The read-back note names the version and each part read, by id and label
  as above, and says the model asked the caller to confirm it (whose voice,
  below). After a change
  that follows a read-back, that note still says what the caller heard, and
  the next current quote says what the quote holds now.
- No amount can reach the model through either one, by construction. Their
  fields are a version number and menu ids taken from the quote form, which
  holds nothing else (section 2, I2). Their notes are built from those ids
  and the menu's labels, and a money-shaped label is refused when the menu
  loads (section 3). No price function is called to build them, so I9 holds
  without any check after the fact.

Caller speech is passed through as Twilio transcribed it, so a number the
caller says does reach the model. That is the caller's number, not ours (I9).

**Price questions.** To answer a price question the model emits
`say_price(item)`. The call session validates `item`, and if `vehicle_class`
is set it speaks the template filled from `item_price`. If `vehicle_class` is
unset it asks for the vehicle instead.

- `item` must be the id of a package or an add-on in the menu. Anything else
  is rejected (6.4) and nothing is spoken for it. The item does not have to
  be part of the caller's selection: a caller may ask what something costs
  before choosing it.
- `vehicle_class` is the one in the selection at the moment the proposal is
  applied. Proposals of one response are applied in order (6.4), so a
  `set_vehicle_class` earlier in the same response counts.
- With no vehicle class set, the proposal is accepted and the call session
  speaks a fixed line that asks what vehicle the caller has. That line holds
  no amount.
- `say_price` changes nothing else: not the selection, the version, the state,
  `pending_read_back` or a confirmation already made. It is accepted in
  `COLLECTING`, `READ_BACK` and `CONFIRMED`. Like every proposal it is
  rejected once a hand-off has started.
- A price answer is not a read-back. It never promotes a version and a "yes"
  after it confirms nothing unless 6.2 rule 5 holds for a read-back.

**How a price answer sounds** (revision 21). The system prompt used to tell
the model "You do not know any price". On the first live call the model
passed that on to the caller: "I can't give you those costs myself. Let me
look them up." The second recorded run had the same kind of line: "I'll look
up that price for you." A caller does not need to know how a price reaches
them. So the system prompt:
- does not tell the model that it does not know prices;
- tells it that a price is said for it, in its voice, right after its
  reply, when it calls `say_price`;
- tells it never to say that it cannot give a price, does not know one, or
  has to look one up or check it. It writes no reply beside `say_price`, or
  a short lead-in such as "Sure.";
- tells it that when the caller asks the prices of several items, it calls
  `say_price` for each. When the caller asks about the add-ons in general,
  it called `say_price` for each add-on until revision 33; since then it
  calls it for each add-on the add-on question named, and no other, so
  a caller with an exterior detail who says "yes, tell me about those"
  is not read the prices of services for the inside of the car. When it
  cannot tell which item the caller means, it asks.

Since revision 33 a price answer states the price for the vehicle class
the quote holds once its whole response is applied, not as it stood
when the `say_price` was reached (6.3, "Two proposals in one
response").

The rule against the model stating, estimating, agreeing with, denying or
repeating an amount is unchanged, and so is the backstop (I1, I9). The
model's input still holds no amount (section 12 item 5 (a)), so the
enforcing mechanism below is unchanged. Dropping the sentence removes a
statement to the model, not that property. The model can still make an
amount up. The backstop does not catch one said without a money word
("Pet hair removal is forty-five."), so the recorded run is read for it
(section 12 item 20 (c)). Each
`say_price` of a response is applied, and its price answer spoken, in order
(order of speech, below). Nothing in code can tell a sentence about looking
a price up from any other sentence. So the evidence is a recorded run, read
reply by reply (section 12 item 20).

**Order of speech from one model response.** The reply text is spoken first,
or, for a response that changes the quote and leaves it incomplete, the
acknowledgement of a change in its place (revision 29, below). Then come
the fixed lines and price answers that its proposals produced, in the
order of the proposals, then the next question below if one is owed. A
read-back that becomes due is sent after all of them (6.2 rule 2), and so is
an add-on question that takes its place.

- When `decline_off_menu` is the only accepted proposal of the response, its
  reply text is not spoken at all. Neither the notes rule nor the backstop
  applies to it, and no neutral line is spoken for it. The off-menu line is
  that response's decline (6.4). A rejected proposal beside it does not
  change this.
- When an accepted proposal of the response changes the quote, its reply
  text is not spoken at all (revisions 24, 25 and 29). A proposal changes
  the quote when it increments `version` (section 4). An accepted no-op,
  such as removing an add-on the quote does not hold, does not, and neither
  does a rejected proposal. As for a decline-only response, neither the
  notes rule, the backstop nor the sentence rule applies to the reply text,
  no neutral line is spoken for it, and it reaches neither Twilio nor the
  model view. The fixed lines and price answers of the response's
  proposals are spoken as before. What acknowledges the change is read
  from the selection with the whole response applied:
  - The selection is complete. A change puts the state at `COLLECTING`
    (6.2), so 6.2 rule 2 speaks next, as soon as no speech is in progress
    and no caller utterance is open: the price line or the add-on
    question when `add_on_offer` is `open` with an add-on to offer, and
    the read-back otherwise. The price line names everything the quote
    holds (6.2 rule 2, revision 33; until then the add-on question
    opened with an acknowledgement, revision 28), and the read-back says
    everything the quote holds. Revision 24 made this rule for the read-back alone,
    and revision 25 widened it to the add-on question.
  - The selection is not complete (revision 29). The call session speaks
    the acknowledgement of a change, below, where the reply text would
    have been spoken.
- When a `confirm(v)` of this response was accepted and the state is
  still `CONFIRMED(v)` once the whole response is applied (revision 32),
  the reply text of this response is not spoken at all, as for a
  response that changes the quote: it reaches neither Twilio nor the
  model view, and neither the notes rule, the backstop nor the sentence
  rule applies to it. The call session speaks the confirmation line,
  below. This is about the confirming response only. A later response in
  `CONFIRMED(v)` that accepts no `confirm` keeps its reply text, so a
  caller who asks "what's next?" after confirming hears the model's
  answer, as today.
- A response that does not change the quote keeps its reply text, unless
  it is a decline-only response, above, is the confirming response,
  above, or holds an accepted `request_handoff` (6.6). The reply text of
  a response with an accepted `request_handoff` is not spoken, for any
  reason code: for `caller_asked` the call session's own line answers
  the caller, and a reply written beside it may offer what 6.6 rules
  out.

**The acknowledgement of a change** (revision 29). When an accepted
proposal of a response changes the quote, the selection with the whole
response applied is not complete, and the state is not `HANDOFF`, the call
session speaks one sentence that says what the quote now holds. It is a
stretch of speech of its own, the first of that response: before the fixed
lines and price answers of the response's proposals, and before the next
question. It is spoken once for a response, however many of its proposals
changed the quote.

The call session builds the sentence from the selection and from nothing
else: no word of it comes from the model, and it does not depend on whether
the response had reply text. It names by menu label what the selection
holds, and holds no amount. With the sample menu's labels:
- a vehicle class: "Got it, your SUV.";
- a package: "Got it, the full detail.";
- either of those and add-ons: "Got it, your SUV, with pet hair removal."
  and "Got it, the full detail, with pet hair removal and engine bay
  cleaning.";
- add-ons alone: "Got it, pet hair removal.";
- nothing, when the change removed the last thing the quote held: "Got
  it."
Add-ons are named in menu order and joined as the add-on question's
acknowledgement joins them (6.2 rule 2). A vehicle class and a package
together are a complete selection, which this sentence follows in one
case only, beside a `did_you_mean` line (revision 34, "Did you mean a
full detail?"): "Got it, the exterior detail for your SUV.", and with
add-ons "Got it, the exterior detail for your SUV, with pet hair
removal."

The sentence says what the quote holds and not what changed, as the add-on
question's does. So a caller who corrects "sedan" to "SUV" hears "Got it,
your SUV.", the same words as a caller who names an SUV first.

It is spoken nowhere else: not when the response changed nothing, not when
the selection is complete, where the add-on question or the read-back
acknowledges, and not when the response handed the call off. Since
revision 34 there is one exception to the second: a response whose
`did_you_mean` line is spoken, since that line holds what would have
acknowledged the change.

The model's input gets a note of it in the model's voice (whose voice,
below): that it told them what their quote holds, naming each item by its
menu id and its label as the other notes do, or that it told them it had
taken the change and that their quote holds nothing yet. The model view
records the sentence as an event of its own, which carries the selection
and no text. The system prompt and the tools do not change.

**The confirmation line** (revision 32). On the operator's test call of
2026-12-26 the caller answered the read-back with "That sounds about
right.", the model's answer held an accepted `confirm` and no reply text,
and nothing was spoken until the caller asked "What's next?" about nine
seconds later. A confirmation was the one accepted proposal that the call
session answered with no line of its own.

When a `confirm(v)` of a response was accepted and the state is still
`CONFIRMED(v)` once the whole response is applied, the call session
speaks the confirmation line. It is a stretch of speech of its own and
the last of that response: after the fixed lines and price answers of
the response's other proposals, in their order, because it ends with a
question and the caller answers what they heard last. It is spoken once
for a response.

The line is: "Your quote is confirmed at {total}. Would you like to change
anything, or are you all set?" Here `{total}` is `amount_words` of the
total in the snapshot for `v` (section 4), and nothing else: not the
quote form as it stands when the line is sent, and no word from the
model. With the sample menu, an SUV exterior detail with clay bar and wax
is confirmed with "Your quote is confirmed at one hundred fifty dollars.
Would you like to change anything, or are you all set?"

- The line is a template (templates, above): it states money, so its
  words are fixed here and its amount comes from the snapshot through
  `amount_words`. It falls under I1 as the read-back does.
- It is spoken for every version that is confirmed. A caller who
  confirms, changes the quote, hears the new read-back and confirms again
  hears the line again with the new total. It does not say that an
  earlier quote is replaced; the text message says that (6.5).
- It is not spoken when the response's `confirm` was rejected (6.2 rule
  5), and not when a later proposal of the same response changed the
  quote: that change puts the state at `COLLECTING` (6.2 rule 1) and
  cancels the confirmation, so rule 2 speaks instead. It is not spoken
  when the response put the call in `HANDOFF`. A response that confirms
  and asks for a person (`caller_asked`) speaks the no-one-available
  line (6.6) and then the confirmation line, last.
- The state stays `CONFIRMED(v)` whether the line is played in full,
  interrupted or not reported as played. The confirmation was the
  caller's answer to the read-back, which they heard in full (6.2 rule
  5); the line reports it and does not make it. The line is not repeated.
- The question it ends with is true today: the caller can still change
  the quote (6.2 rule 1), and nothing else is on offer. The line does not
  offer a booking, a person or a text. When the text message is built
  (6.5), the consent question takes the place of this question on a
  textable call with `sms_consent` `unknown`. When the callback request
  is built, that later revision says where its offer goes.
- The model's input gets a note of it in the model's voice (whose voice,
  below): that it told them their quote is confirmed and asked whether
  they want to change anything. The model view records the line as an
  event of its own, which carries the version and no text and no amount.
  The system prompt and the tools do not change. No recorded situation
  holds an accepted confirmation in its history, so no recorded request
  holds the new event (section 12 item 31 (g)).

**The add-on price line** (revision 33). On the test call the caller
said "How about clay bar?", the add-on was added, and the first time
they heard its price was in the read-back of a quote that had doubled.

`priced` is the set of add-on ids whose price, for the vehicle class the
quote now holds, has been sent as speech by a template that states it:
a price answer, the price line, an add-on price line or a read-back. It
is empty at the start of the call and emptied when the vehicle class
changes, because every amount then changes. "Sent" is enough; the
read-back heard in full stays the one guarantee about money the caller
has agreed to (6.2 rule 5).

With the selection complete before the response is applied, two
proposals are answered by the add-on price line and not as before:
- `add_add_on(id)` for an add-on the selection does not hold and that is
  not in `priced`. It is **held back**: the quote does not change, and
  its outcome tells the model that the price was told first and nothing
  was added.
- an accepted `say_price(id)` for an add-on the selection holds neither
  before the response nor once the response's changes are applied. No
  separate price answer is spoken for it.
An `add_add_on` for an add-on in `priced` is applied as before.

**Two proposals in one response.** Only completeness is read before
the response. Everything else is read so that the order of a
response's proposals does not matter:
- Whether the quote holds an add-on, for `say_price`, is read both
  before the response and after its changes. `say_price(id)` beside an
  applied `add_add_on(id)`, in either order, gets the plain price
  answer and then the read-back: the add-on is in the quote, so the
  caller is not asked whether to include it. `say_price(id)` beside
  `remove_add_on(id)` gets the plain price answer too: they asked what
  the thing they dropped cost. Beside a held-back `add_add_on(id)` it
  is one entry in the add-on price line, not two.
- `priced` is read as the response's vehicle class leaves it. A
  response that changes the vehicle class empties `priced` before any
  of its proposals is tested, wherever the change stands among them.
  So "make it an SUV and add the clay bar" holds the add-on back and
  the add-on price line states it at the SUV's price, in either order.
- A plain price answer reads the vehicle class as the response leaves
  it too. Every price answer of a response is built once the whole
  response is applied, with the vehicle class the quote then holds,
  wherever its `say_price` stands among the proposals; the answers
  stay in the order of their proposals. The oversight review drove it
  from a read-back sedan exterior: `say_price(exterior)` before
  `set_vehicle_class(suv)` said the sedan's sixty dollars, and the
  other order the SUV's seventy five. Both now say the SUV's.
- A response that causes the add-on price line settles `add_on_offer`
  for the whole response (6.2 rule 2), so a vehicle class or package
  change beside it does not put `price_line` back to `open`: the
  add-on price line states the amount and the total of the changed
  quote.
- An applied add or removal beside a held-back add or a price question
  for another add-on: the change is applied, the add-on price line is
  the response's last speech with the total of the changed quote plus
  that add-on, the state is `COLLECTING` (6.2 rule 1), and the
  read-back follows the caller's answer.
- `confirm` beside each of these is ruled by 6.2 rules 1 and 5: beside
  an applied change, the change cancels it or makes its version stale;
  beside the add-on price line it is rejected; beside a plain price
  answer it confirms, price answer first. When the selection was not
complete before the response, nothing is held back, also in the
response that completes it ("an SUV, the exterior detail and a clay
bar" in one answer): the add-on is applied, `add_on_offer` stays `open`
(6.2 rule 2), and the price line states it with its amount and the
total so far.

The line is a template, spoken once for a response, for the add-ons of
those proposals in the order of the proposals, each once. For one
add-on: "{Label} is an additional {price}, which would bring your total
to {total}. Would you like me to include that?" For several: each as
"{Label} is an additional {price}.", then "Would you like to add any of
those?", with no total: the caller has not said which they want, and
the read-back states the total of what they pick before anything is
confirmed. `{price}` is `item_price` for the add-on and the vehicle
class, `{total}` is the `quote` total of the selection with the
response applied and that add-on added, and each is spoken through
`amount_words`. With the
sample menu: "Clay bar and wax is an additional seventy five dollars,
which would bring your total to one hundred fifty dollars. Would you
like me to include that?"

- It is the last speech of its response, after the response's other
  fixed lines and price answers. The reply text of that response is not
  spoken at all, as for a response that changes the quote: it may say
  the add-on was added.
- When it is sent, its add-ons join `priced`, and
  `add_on_price_question` holds them until the question is answered.
- **After a read-back.** When the line is sent in `READ_BACK(v)`, the
  state moves to `COLLECTING`, with `pending_read_back` cleared and the
  version unchanged. So after a "no" the read-back of `v` is spoken
  again (6.2 rule 2) and asks about the quote again before a yes can
  confirm it, and after a "yes" the add-on is applied and the read-back
  of the new version follows.
- **After a confirmation.** In `CONFIRMED(v)` the state does not change
  when the line is sent: the confirmed quote stands until something
  changes it. A "yes" that adds the add-on cancels the confirmation by
  6.2 rule 1 and the new read-back follows. A "no" leaves `CONFIRMED(v)`.
- **How it is answered.** `add_on_price_question` is emptied by the
  first of the three events that settle a line (6.2 rule 2), counted
  from when the add-on price line was sent, with two exceptions. A
  model result whose spoken reply text asks the caller something, or
  whose `did_you_mean` line is spoken (revision 34), leaves it as it
  is: the caller asked "what does that do?", the model explained and
  asked whether they want it, and their next yes is still an answer
  about the add-on. And a model result that is a yes sent as
  `confirm` leaves it as it is, once (a yes to another question,
  below). A vehicle class change empties it, with `priced`. Once it is
  empty, 6.2 rule 2 and the rule against silence say what is heard
  next: after an add, the read-back; after anything else in
  `COLLECTING`, the read-back; in `CONFIRMED`, the response's own
  speech, or the confirmation line where the all-set line would be
  spoken (a yes to another question, below).
- The model's input gets a note of the line in the model's voice: that
  it told them what each add-on would add, naming each by its menu id
  and label, and what the total would be, and asked whether to include
  it. The model view records the line as an event of its own, which
  carries the add-on ids and no amount.

**A line that waits** (revision 34). The add-on price line is the last
speech of its response, and earlier speech may still be playing, so it
can wait before it is sent. The review of revision 33's code drove a
call where it waited while a later answer changed the vehicle to a van:
the caller heard the SUV's amounts and total, and their yes then added
the add-on at the van's price.
- The line is built in the step that sends it, as the price line and
  the read-back are. It states the quote as it is then: the amounts for
  the vehicle class the quote holds, and the total for its package and
  add-ons. `priced` and `add_on_price_question` are filled when it is
  sent, as before, so they are filled with what was said.
- It is still spoken after such a change. The caller asked, and the
  outcome already told the model they were told the price.
- Two add-on price lines never wait together. When a response causes
  the line while another still waits, the waiting one is taken out, and
  the new line names its add-ons first and then the new ones, each
  once. It is the last speech of the newer response. So the caller is
  asked one question, and never hears the same sentence twice in a
  row.
- An add-on that is settled while its line waits is not asked about.
  When a response adds or removes an add-on that a waiting line names,
  the add-on is taken out of that line as the response is applied, and
  the line is dropped when none is left. The review drove both: a
  caller who withdrew the clay bar and was then asked whether to
  include it, and a second line for an add-on the quote had come to
  hold. A response that drops the line is then treated as if no line
  had waited, so what 6.2 rule 2 and the rule against silence make due
  is spoken for it.

**A yes to another question** (revision 33). A "yes" confirms a quote
only when the read-back's question, or the confirm question, was the
last one the caller was asked. The model is told to call `confirm` when
the caller says yes after a read-back, and it cannot always tell which
question a bare "yes" answers. Two things can put another question in
front of the caller: the add-on price line, and a reply of the model's
own that asks something. The oversight review drove both on the code of
revision 31: a reply ending "Would you like that added?", the read-back
straight after it, a yes sent as `confirm`, and the quote confirmed
without the add-on.

- **Which question was last.** `quote_asked` records it. It goes from
  false to true only at a speech end (6.2a), of a read-back of the
  current version or of the confirm question, and only when that
  stretch was played in full: the same test 6.2 rule 4 puts to the
  read-back. Sent is not heard. Every token is sent before the caller
  hears it, so a caller who talks over the confirm question has not
  been asked it, the field stays false, and their yes is a yes to
  whatever came before. A confirm question that is interrupted or not
  played in full is spoken again by the next bullet but one. The field
  becomes false as soon as the add-on price line or a spoken reply of
  the model's that asks the caller something begins to be sent, and
  when the state leaves `READ_BACK`: in that direction the safe side
  is the early one. Nothing else changes it: a reply that asks nothing, a
  price answer, the no-one-available line and the off-menu line put no
  question to the caller. 6.2 rule 5 is the one accept rule and reads
  this field.
- **Held.** When the spoken reply text of a response asks the caller
  something, by the test of the next question (below), and the state
  once the response is applied is `COLLECTING` with the selection
  complete, `READ_BACK` or `CONFIRMED`, `held` becomes true when the
  reply's last token has been sent. While `held` is true nothing that
  6.2 rule 2 makes due is spoken: not the price line, not the add-on
  question and not the read-back. The caller is answering the model's
  question, and a line with a question of its own would be a second
  question on top of it. `held` becomes false at the first of the three
  events that settle a line (6.2 rule 2), counted from when that reply
  was sent. A response whose own reply asks again holds again. What is
  heard when the hold ends depends on the state:
  - in `COLLECTING`, what 6.2 rule 2 makes due is spoken as usual;
  - in `READ_BACK(v)`, the quote is asked about again (next bullet);
  - in `CONFIRMED(v)`, the response's own speech, and where the all-set
    line would be spoken, the confirmation line (below).
- **The quote is asked about again.** In `READ_BACK(v)`, whenever a
  response has been applied, or a hold has ended by silence, and the
  state is still `READ_BACK(v)` with `quote_asked` false, `held` false
  and `add_on_price_question` empty, the call session speaks the
  confirm question as the last speech of that response. So every way a
  hold ends there puts the quote's question last: after a reply that
  explains and asks nothing, after the no-one-available line, after an
  off-menu line alone, after a rejected `confirm`, and after silence.
  `quote_asked` becomes true at that question's speech end when it was
  played in full, and an utterance that began before that speech end
  is not a yes to it (6.2 rule 5). A `confirm` from such an utterance
  finds the field false: it is rejected for this reason, its reply is
  dropped, and the confirm question is spoken again (below).
- **No confirmation.** 6.2 rule 5 rejects a `confirm`, whatever version
  it names, when `add_on_price_question` is not empty or `held` is
  true as its response begins to be applied, in every state,
  `CONFIRMED` included, in `READ_BACK` when `quote_asked` is false
  then, and when its own response causes the add-on price line (6.2
  rule 5). That includes the response that answers the question or ends
  the hold: its `confirm` is the yes to the other question. When one of
  these is why, it is the reason given, ahead of any other reason of
  rule 5. Its outcome tells the model that they were answering another
  question and the quote was not confirmed. A `confirm` in `CONFIRMED`
  with no hold and no add-on price question unanswered is rejected as
  before, and item 31 (d2)'s all-set line stands.
- **What is heard then.** When a response has a `confirm` rejected for
  this reason and no accepted proposal that changes the quote, its
  reply text is not spoken at all: it may say the add-on was added or
  the quote confirmed. The oversight review drove that in `CONFIRMED`:
  "Great, I've added it." was spoken and the snapshot held no add-on.
  The call session speaks instead:
  - with the add-on price question unanswered, the add-on price line
    again, and the question stays unanswered. This happens once for a
    line. If the next model result is again such a response, the
    question is emptied and the next bullets apply, so a model that
    keeps sending `confirm` cannot loop the caller;
  - otherwise in `READ_BACK(v)`, the confirm question, so the next yes
    is a yes to the quote (the next bullet is the whole rule there);
  - otherwise in `COLLECTING`, what 6.2 rule 2 makes due: the price
    line, the add-on question or the read-back;
  - otherwise in `CONFIRMED(v)`, the confirmation line of 6.3 with the
    total of the snapshot of `v`, and not the all-set line. After a yes
    to an add-on, "you're all set" would sound as if it had been added.
    The confirmation line says what is confirmed and asks whether to
    change anything.
  A response with such a rejected `confirm` and an accepted change
  follows the rules for a change: its reply text is not spoken and the
  read-back follows.
- **Any rejected `confirm` in `READ_BACK(v)`.** One rule, in place of
  a list of reasons: in `READ_BACK(v)`, a response whose `confirm` is
  rejected for any reason of 6.2 rule 5, with no accepted proposal that
  changes the quote and no add-on price line, has its reply text
  dropped, and the confirm question is its last speech, after any
  price answer or fixed line of its other proposals. No rejected
  `confirm` there leaves a reply that says something was confirmed or
  added. This covers the caller who starts "ok yes" before the confirm
  question ends while it still plays in full with no interrupt:
  `quote_asked` is true by then, the `confirm` fails only the
  eligibility point, and without this rule "Great, I've added it."
  would be spoken with no question after it. It also covers a stale
  version, a version never read, and the plain early yes after a
  read-back with reply text beside it, which revision 32 left spoken.
- **The reply beside any rejected `confirm`** (revision 34). The rule
  above is not only `READ_BACK`'s. In every state, while the selection
  is complete, a response whose `confirm` is rejected for any reason of
  6.2 rule 5, with no accepted proposal that changes the quote, has its
  reply text dropped. The review drove "Great, I've added it." spoken
  in `COLLECTING` and in `CONFIRMED` behind an add-on price line that
  still waited, with nothing added.
- **A question that stands or waits comes first** (revision 34). The
  confirm question of the two rules above is not spoken while `held` is
  true, or while a reply that will hold, a `did_you_mean` line or an
  add-on price line still waits to be sent. That question is the last
  one put to the caller, and the quote is asked about again when it has
  been answered.
- **An older turn's result** (revision 34). While `held` is true or
  `add_on_price_question` is not empty, or while speech that will set
  one of them still waits to be sent, a model result for a turn whose
  final `prompt` arrived before that question's last token was sent is
  not the caller's answer to it. Its proposals are applied and their
  own lines are spoken as usual, and a `confirm` in it is rejected
  (above). The call session adds no question and no closing line for
  it: not the confirm question, not the confirmation line, not the
  all-set line and nothing that 6.2 rule 2 makes due. This is not the
  silence of the rule below: the question is being spoken or is about
  to be. Until this revision, in `CONFIRMED`, such a result put "You're
  all set." after "Would you like me to include that?".
- **After a wait that was abandoned, in `CONFIRMED`** (revision 34). A
  hold ends, and the add-on price question is emptied, also when the
  wait for the answering turn's model result ends with no result: by
  the model-failure row of section 7, or by an `interrupt` that
  abandons the request. No response was applied then, so nothing was
  spoken for it. The next response applied in `CONFIRMED(v)` counts as
  the one that ended the hold or emptied the question: where the
  all-set line would be spoken for it, the confirmation line is. The
  caller is still answering the other question, in other words.
- **The all-set line after another question.** In `CONFIRMED(v)`, a
  response that ends a hold or empties the add-on price question, and
  for which the all-set line would be spoken (6.3, no silence), gets
  the confirmation line instead, for the same reason. The model view
  records it as it records any confirmation line. No snapshot is taken
  or changed.

**The system prompt** changes with this revision. Each sentence it has
about the add-on question, add-on prices and `confirm` was read against
the rules above, and these become false or are added:
- "the add-on question is asked for you, once, right after your reply:
  it names the add-ons the quote does not hold and asks whether they
  want any" becomes: when the quote first has a vehicle class and a
  package, its price is said for the model, and then extras that go
  with the package are offered for it; the model offers no add-on
  itself.
- "ask them nothing in that reply, or they would hear two questions at
  once" is removed. The call session keeps the two apart (held, above).
- "When they answer the add-on question, choosing add-ons or none,
  reply with a short acknowledgment that asks nothing ... because the
  read-back is said for you right after it" is removed, with its
  example. An add-on they choose is recorded with `add_add_on`, and
  what follows is said for the model.
- "When they ask about the add-ons in general, call say_price for each
  add-on" becomes: when they ask to hear about the extras just offered,
  the model calls `say_price` for each add-on the offer named, which
  its note lists, and for no other.
- "When the quote is complete and they have answered the add-on
  question, the read-back is said for you on its own" becomes: prices
  and the read-back are said for the model when they are due.
- Added: an add-on is added only after the caller has heard its price.
  When a tool result says the price was said first and nothing was
  added, the model waits for their answer and calls `add_add_on` again
  on a yes.
- Added to "Call confirm for nothing else": never for a yes to a
  question about an add-on or to a question of the model's own.
The sentences on what the model never tells the caller will be said
next, on never stating an amount, and on `say_price` for one item or
several named items stand.

**How the agent sounds** (revision 34). Four things the caller hears
change, and some words of the lines. None of them changes an amount, a
snapshot or what a yes confirms.

**The caller's name for the vehicle.** On the test call the caller said
"I have a 2017 Jeep Cherokee... Grand Cherokee." and heard "Got it,
your SUV." The menu's label is right for the price and wrong for the
conversation.
- `set_vehicle_class` takes an optional second argument, `spoken_name`:
  the year, make and model as the caller said them. The call session
  keeps it in `vehicle_name`, a field of the call that starts empty.
- **Admission.** One named check at the call session decides whether a
  name is kept. The model's schema says only that it is a string: the
  test reads what the caller said in this call, which no schema can
  state. A name is kept when all of these hold, and is otherwise not
  used:
  - it holds only letters, digits, spaces, hyphens and apostrophes,
    and each hyphen or apostrophe stands between two letters or digits.
    "-Tahoe", "Tahoe-" and "F--150" are not used;
  - split into words at spaces, at hyphens and wherever a letter meets
    a digit, it has one to six words. So "F150" and "F-150" are the
    same two words;
  - its words appear in the same order, compared without case, among
    the words of one final `prompt` of this call, or of two final
    prompts in a row taken as one text. The prompt is split the same
    way, and every other character in it separates words. Words may lie
    between them: "2017 Jeep Grand Cherokee" is admitted from "I have a
    2017 Jeep Cherokee... Grand Cherokee.", and "Ford F-150" from "A
    Ford, uh, F-150.";
  - it is not money-shaped (the backstop's predicate, below), and none
    of its words is a number word or a unit that `amount_words` writes
    an amount with ("sixty", "hundred", "dollars"). That list is read
    from the module that owns it. A template says the name beside an
    amount, and "Tahoe for sixty" would put a number that is not from
    the quote into a price sentence. The word "and" is admitted, by
    name: `amount_words` writes "seventy five dollars and fifty cents",
    and "Chrysler Town and Country" is a vehicle.
  A name that is kept is kept with one space between its words and none
  at its ends, however it was sent: "Grand  Cherokee " is kept as
  "Grand Cherokee".
  So the model can only choose among words the caller said. It cannot
  write a name. A name in digits that the caller said, such as "Tahoe
  60", is admitted: it is the caller's own word, and no price, snapshot
  or text message reads the name.
- **What a refused name changes.** Nothing else. The vehicle class is
  set as if no name had been sent, and the outcome tells the model that
  the name was not used and that a name must be words they said.
- **When it is kept and when it goes.** A `set_vehicle_class` for a
  different class replaces the name with the one it brings, or with
  none. One for the class the quote already holds keeps the name when
  it brings none, or none that is admitted, and replaces it when it
  brings an admitted one. So a repeated call does not lose "Grand
  Cherokee".
- **A year alone, or a corrected year** (revision 35). A caller who
  gave "2017 Grand Cherokee" and then says "Sorry, it's a 2018" has
  said one new word. By the test above "2018 Grand Cherokee" is not
  used, because "Grand Cherokee" was not said beside or after "2018",
  and "2018" alone is kept as the whole name, which loses "Grand
  Cherokee". So one more form is kept, and only in a
  `set_vehicle_class` for the class the quote already holds, while the
  call holds a name: a name that is a year alone, or a year followed by
  exactly the held name without its year, compared word by word without
  case. It is kept as that year and then the held name without its
  year: "2018 Grand Cherokee" from either "2018" or "2018 Grand
  Cherokee".
  - A year is a word of four digits that begin with 19 or 20, as in
    the read-back. The held name's year is its first word when that is
    a year, and otherwise its last word when that is one: a caller who
    said "It's a Jeep Cherokee, 2017." holds "Jeep Cherokee 2017", and
    "Sorry, a 2018." is kept as "2018 Jeep Cherokee" from either "2018"
    or "2018 Jeep Cherokee". The new year goes in front. What the
    read-back leaves out does not change: a year in front only.
  - The year must be a word of a final `prompt` of this call, as for
    any name. The other words were admitted when they were said. So
    every word is still the caller's, and the model has written none.
  - A held name with no year gets one the same way: "It's a 2018" after
    "Grand Cherokee" is kept as "2018 Grand Cherokee". When the held
    name is a year alone, the new year takes its place.
  - When the result would have more than six words, the name is not
    used and the held name stays.
  - Nothing else changes. A year followed by other words ("2018
    Wagoneer") is judged by the test above. So is any name beside
    another class, and a year when the call holds no name, which is
    kept as the whole name as before.
- **Where it is spoken.** In place of the vehicle class's label in
  "your {label}": in the acknowledgement of a change, the price line, a
  price answer and the read-back. The need in the read-back is only
  that no digit, hyphen or apostrophe is spoken there. So the read-back
  leaves out a first word that is a year, four digits that begin with
  19 or 20, and uses what is left when that holds only the letters a
  to z, in either case, and spaces. Otherwise, and when nothing is
  left, it says the menu's label. "2017 Jeep Grand Cherokee" is read
  back as "your Jeep Grand Cherokee", and "F-150" as "your pickup
  truck". The traces never showed how Twilio reports digits, hyphens
  or apostrophes as played (6.2, "What the trace did not show"), and
  the read-back is the one line where that matters:

  | Line | What depends on it being reported played in full | Name with a digit, hyphen or apostrophe |
  |---|---|---|
  | Acknowledgement of a change | Nothing | Spoken |
  | Price line | Nothing: it is `asked` when its last token is sent (6.2 rule 2) | Spoken |
  | Price answer | Nothing: an add-on is priced when the answer is sent | Spoken |
  | Read-back | It is promoted only when played in full, and two in a row that are not end the call (6.2a) | A year in front is left out and the rest spoken. With any other digit, a hyphen or an apostrophe, the menu's label is spoken |

  A price answer in a response that also sets the vehicle class uses
  the name that response leaves, as it uses the class it leaves.

  A later revision lifts this once a trace shows such text reported as
  it was sent. That trace belongs to the plan for giving callers time
  to finish, which must hold a phrase with a year, one with a hyphen
  and one with an apostrophe.
- **Where it is not used.** The snapshot, the text message and the
  model's quote note name the vehicle class by its menu label. They are
  records of what was priced. The quote note adds the name after the
  label, as words they used, so the model knows it.
- **A change of the name alone** ("no, it's a Wagoneer") increments no
  version: the price and the snapshot would be the same. The reply text
  beside it is not spoken, as after any change. It is acknowledged by
  the price line when that is the next speech of the response, since
  the price line says the name. It is acknowledged by the read-back
  when that is the next speech of the response and the read-back says
  the kept name whole: "Wagoneer" is, and "2018 Grand Cherokee" and
  "Ford F-150" are not, because the read-back leaves the year out of
  the first and says the menu's label for the second (revision 35).
  Otherwise it is acknowledged by "Got it, your Wagoneer." as the first
  speech of the response, and a read-back that is due follows it: "Got
  it, your Ford F-150." and then the read-back, which says "your pickup
  truck". Nothing depends on the acknowledgement being reported played
  in full, so it may hold a digit, a hyphen or an apostrophe. The model
  view records it by a marker that holds no name, and the model is
  shown a note that says only that it told them it had their vehicle as
  they said it; the current-quote note carries the name. In
  `READ_BACK(v)` the confirm question follows as the last speech of
  the response. Beside an accepted `confirm` of that response the
  confirmation line follows it: "Got it, your Wagoneer." and then the
  confirmation line. In `CONFIRMED(v)` nothing follows it: the
  confirmed quote is the same.
- The system prompt tells the model to pass the year, make and model
  only, as they said them, and no other word: not "my", not "wife's".
  "Your my wife's Tahoe" would pass the test above, so this is the
  model's to get right, and a recorded situation checks it (section 12
  item 33 (j)).
- The name is the caller's speech. It lives as long as the call. It
  reaches a log only inside a spoken line, and spoken lines are logged
  only while the speech debug setting is on (section 11).

**"Did you mean a full detail?"** The caller said "4 detail". The model
wrote no reply, so the call session asked the next question, and they
heard every package again. A reply of the model's that asks would have
kept that list back, and the model could have asked in its own words;
what it lacks is a way to ask that names a menu item and nothing else.
- `did_you_mean(item)`, where `item` is the id of a package or an
  add-on. The call session speaks "Did you mean {a or an} {label}?" for
  a package and "Did you mean {label}?" for an add-on: "Did you mean a
  full detail?", "Did you mean an exterior detail?", "Did you mean clay
  bar and wax?". The article is "an" before a label whose first letter
  is a, e, i, o or u, and "a" before any other.
- Vehicle classes are left out. For an unclear vehicle the model's own
  question ("Is that an SUV or a car?") is better, and it already
  holds.
- **Its place.** It is the last speech of its response, after the
  acknowledgement of a change, a price answer, the off-menu line and
  the no-one-available line. In `COLLECTING` with the quote incomplete
  it takes the place of the next question, which is not asked for that
  response: "Got it, your Grand Cherokee. Did you mean a full detail?"
  The reply text beside it is not spoken and not recorded.
- **It is a question that is not the quote's.** When its last token is
  sent, `quote_asked` becomes false, and `held` becomes true in the
  states where a reply that asks holds: `COLLECTING` with the quote
  complete, `READ_BACK` and `CONFIRMED`. Everything "A yes to another
  question" says of a reply of the model's that asks is said of this
  line too: a `confirm` in the next response is rejected, what 6.2 rule
  2 makes due waits, and the hold ends by the same three events. The
  caller's yes is the model's to act on, with `set_package` or
  `add_add_on`.
- **With other proposals of the same response:**

  | Beside it | What happens |
  |---|---|
  | An accepted `set_package`, when the line names a package | The line is not spoken: a package was chosen. Its outcome says it was not asked. When the line names an add-on it is spoken, as in "Any other accepted change": in "a full detail with the play bar" the package is set and the add-on is asked about |
  | An accepted `add_add_on` or `remove_add_on` of the add-on it names | The line is not spoken: the response settled that item |
  | A response that causes or repeats the add-on price line | The line is not spoken: that line is the last speech and asks its own question |
  | A `confirm` | The `confirm` is rejected (6.2 rule 5), and the line is spoken |
  | A second `did_you_mean` | The second is rejected |
  | A hand-off for `cannot_understand` | The line is not spoken: the call is handed off |
  | Any other accepted change | The change is applied, the acknowledgement of a change is the first speech of the response, and the line is the last. That holds with the quote complete too, where the acknowledgement is otherwise left to the price line or the read-back: this line holds both, so without it the change would not be heard. "It's a van, and 4 detail" with a complete quote is heard as "Got it, the exterior detail for your van. Did you mean a full detail?" |
  | `say_price`, `decline_off_menu`, `request_handoff(caller_asked)` | That proposal's line first, then this one |

- The model's input gets a note of it in the model's voice, and the
  model view records it with its item.

**The package question.** When the menu holds `package_question`
(section 3), those words are the package question, wherever it is
asked. When it holds none, the question names each package by its
label, as before. The feedback asks for "the inside cleaned, the
outside, or both" in place of three package names the caller has not
heard yet.

**An add-on's description opens its price line.** The add-on price line
for one add-on is, since revision 34: "{description} That's an
additional {amount}, which would bring your total to {total}. Would you
like me to include that?" With the sample menu: "Our clay bar treatment
comes with a hand wax. It lifts embedded grit out of the paint and
leaves it smooth and protected. That's an additional seventy five
dollars, which would bring your total to one hundred fifty dollars.
Would you like me to include that?"
- When the line is repeated after a yes sent as `confirm` (above), it
  is spoken without the description, in revision 33's words: they have
  just heard it.
- The line for several add-ons is unchanged. Each description in turn
  would make it too long to follow.
- There is no tool that reads a description out. The model reads every
  description and answers "what does that include?" in its own words;
  the feedback asks for that freedom wherever no price, confirmation or
  end of the call is at stake. "What does the clay bar do?" is a
  recorded situation, and an answer there that invents something would
  be the evidence for a tool.

**The words of the lines.** Same data, same amounts through
`amount_words`, new words:

| Line | Until revision 34 | Since revision 34 |
|---|---|---|
| The vehicle question | "What kind of vehicle do you have?" | "What kind of vehicle are we working with?" |
| The price line, when the package changed since a price line was last sent | "Got it. The exterior detail for your SUV is seventy five dollars. How does that sound?" | "Sure, we can do the exterior detail. For your SUV, that's seventy five dollars. How does that sound?" |
| The read-back, no add-on | "Here is your quote. Exterior detail for your SUV, seventy five dollars. Your total is seventy five dollars. Does that sound right?" | "You have an exterior detail for your SUV. Your total is seventy five dollars. Does everything sound right?" |
| The read-back, with add-ons | "Here is your quote. Exterior detail for your SUV, seventy five dollars. Clay bar and wax, seventy five dollars. Your total is one hundred fifty dollars. Does that sound right?" | "You have an exterior detail for your SUV for seventy five dollars, and clay bar and wax for another seventy five dollars. That brings your total to one hundred fifty dollars. Does everything sound right?" |

- The "Sure, we can do" words are used when the package the quote
  holds is not the one the last price line sent in this call named,
  whether or not the vehicle class changed too. They are not used when
  no price line has been sent yet, however often the package changed
  before the quote was complete, or when only the vehicle class
  changed: those keep revision 33's words. After a change of package,
  add-ons the quote holds follow as before: each with its amount, then
  the total so far.
- The read-back with several add-ons names each with "for another" and
  its amount, in menu order, with a comma after each and "and" before
  the last: "... for one hundred seventy dollars, pet hair removal for
  another forty dollars, and odor treatment for another fifty five
  dollars." The package takes "a" or "an" by the rule of
  `did_you_mean`.
- The read-back says "You have" and not "You've got". It is the line a
  mismatch can fail (6.2a), and no trace shows an apostrophe reported
  as played. The same later trace settles it.
- **Lists.** Where a line names two things joined by "and", and one of
  them holds the word "and" itself, a comma goes before the joining
  "and": "clay bar and wax, and odor treatment". Without it the caller
  hears three things. Three or more already take commas.
- Wherever this contract quotes one of these lines in its earlier
  words, as an example or in an evidence item written before revision
  34, it is read with the words above. Section 12 item 33 (k) lists the
  evidence items that quote one.

**The system prompt** changes with this revision as well. Added: that
the model passes the caller's year, make and model with the vehicle
class, in their words and no others; that when it is not sure which
package or add-on they named, it calls `did_you_mean` for the one it
thinks they meant, writes no reply beside it, and acts on their answer;
and that it answers what an item includes from the menu's description,
in its own words, stating no price.

**No response is answered with silence** (revision 32). The test call's
silence was one case of a wider gap: a response that speaks nothing, in
a state where the call session had no line of its own. This is the one
rule for it. When a response has been applied, the call is not in
`HANDOFF`, and nothing is spoken for the response (no reply text that is
spoken after notes and the backstop, no fixed line, no price answer and
no confirmation line), the call session speaks, by the state the
response leaves:

| State after the response | What the call session speaks |
|---|---|
| `COLLECTING`, quote incomplete | The next question, below. It also follows spoken reply text that asks nothing, as before |
| `COLLECTING`, quote complete | What 6.2 rule 2 makes due: the price line, the add-on question or the read-back. Since revision 33 every model result settles a line that is `asked`. A response that sets `held` has spoken a reply, and one that leaves `add_on_price_question` not empty has spoken the add-on price line or a reply, so neither is silence |
| `READ_BACK(v)` | The confirm question: a fixed line that asks whether the quote they heard is right. It holds no amount and names nothing |
| `CONFIRMED(v)` | The all-set line: it says the caller is all set and thanks them for calling the business by its name. It holds no amount and offers nothing |

The first two rows are rules this contract already had. The last two
are new.

- **The confirm question.** The read-back ends by asking whether it
  sounds right. A caller who answers with something the model takes no
  action on, or whose "yes" is rejected because they began before the
  read-back's speech end (6.2 rule 5), would hear nothing. They hear the
  question again, without the quote. It changes no state: the state
  stays `READ_BACK(v)`, and a later eligible "yes" confirms `v` as it
  would have.
- **The all-set line.** The confirmation line asks "or are you all
  set?", and the natural answer is "yes". The system prompt tells the
  model to call `confirm` on a yes, and that second `confirm` is
  rejected, because the state is no longer `READ_BACK` (6.2 rule 5). The
  caller hears the all-set line. It is not the confirmation line: it
  states no total and asks nothing. The call does not end; the caller
  hangs up, or speaks again and is answered.
- Each of the two is spoken for every response that meets the
  condition. A response with spoken reply text, a price answer or a fixed
  line of its own, the no-one-available line included (6.6), gets
  neither, with the exceptions revision 33 makes in "A yes to another
  question", below: in `READ_BACK(v)` the confirm question also follows
  such speech when the quote's question was not the last one heard, and
  whenever the response's `confirm` was rejected; and in `CONFIRMED(v)`
  the confirmation line takes the all-set line's place after another
  question.
- The model's input gets a note of each in the model's voice, and the
  model view records each by its kind, as it does the other fixed lines.
  No recorded situation holds a response that meets the condition in
  `READ_BACK` or `CONFIRMED` in its history, so no recorded request
  holds either (section 12 item 31 (g)).

**The next question.** The model's reply is normally where the next question
to the caller is, and a response can leave it out. In the first recorded
model run, all fourteen answers to the caller's first turn set the vehicle
class and wrote no reply. Thirteen of the fourteen answers to a price question
wrote no reply beside `say_price`, and the fourteenth wrote only a note. In
the second run every first-turn answer again wrote no reply, and one price
answer wrote only "I'll look up that price for you.", which asks nothing.

So when a response is applied in `COLLECTING`, the quote is not complete, and
no reply text that is spoken asks the caller anything, the call session asks
for the first missing part after the response's other speech. Since
revision 29 no reply text is spoken after a change, so a response that
changes the quote and leaves it incomplete always gets the next question
from the call session, after the acknowledgement of the change. Spoken reply
text asks the caller something when one of its spoken sentences, after notes
and the backstop, ends with a question mark, counting a question mark that
only closing quotation marks follow. A question mark inside a removed note or
a held-back sentence does not count, because it is not spoken. Spoken reply
text asks nothing in four cases:
- the response has no reply text;
- notes and the backstop left none of it;
- a decline replaced it;
- each of its spoken sentences ends with some other mark.

- No vehicle class: the fixed line of price questions that asks what vehicle
  the caller has, unless a proposal of this response already produced it.
- A vehicle class and no package: the package question, a fixed line that
  asks which package the caller wants and names each package by its menu
  label, in menu order. It holds no amount.

Add-ons are optional, so the next question never asks for one. A complete
quote gets the price line and the add-on question once each, and then
its read-back (6.2 rule 2).
- The system prompt tells the model that the price and the offer of
  extras are said for it when the quote first has a vehicle class and a
  package, and not to offer add-ons itself. Since revision 33 it no
  longer tells the model to ask nothing in that reply: a reply that
  asks holds those lines for a turn (a yes to another question, above).
- The notes of the price line and of the add-on question name the model
  as the one who spoke, as every note that reports speech does (the
  model's voice, below). The add-on question's note names each add-on
  the question named, which is the list the model prices when the
  caller asks to hear about them.
- The add-on follow-up after a price-only answer (revision 21) is
  retired with that answer (6.2 rule 2).

**Tool calls, and replies before a line said for the model** (revision 22).
The fifth recorded model run, made for row 5g, showed four ways a production
answer went wrong (section 12 item 21 (a)):
- At `package_chosen` the vehicle class is set and the caller names only the
  package. Every production answer of the primary model made a second call.
  Four set a part to the value it already held (the vehicle class, or the
  package a second time), which changes nothing. One added pet hair
  removal, which the caller never asked for. The system
  prompt said what to do "when your tool calls give the quote its vehicle
  class and package for the first time", which can be read as an
  instruction to give the quote both.
- At `open_question` one answer asked which package the caller wanted, and
  nothing about their vehicle. A reply that asks something gets no next
  question from the call session, so that caller was asked for a package
  before a vehicle.
- At `add_on_no` every production answer of the primary model told the
  caller that the quote was complete or that the read-back would follow:
  "The quote is complete, so I'll read it back to you now." The system
  prompt tells the model that the read-back is said for it on its own, and
  the model passed that on to the caller, as it once passed on that it had
  to look a price up (How a price answer sounds, above).
- At `drop_all_add_ons` one answer of the fallback model said "The caller
  wants to drop all three add-ons." It narrates (the model's voice, below).

So the system prompt:
- tells the model to call a tool only for what the caller has just asked
  for: never to set again a part the quote already holds as the caller
  wants it, and never to add an add-on the caller did not ask for;
- told the model, until revision 33, that the add-on question is said
  for it right after its reply when the quote first has a vehicle class
  and a package, and to ask the caller nothing in that reply; and that
  when the caller answers the add-on question, its reply is a short
  acknowledgment that asks nothing. Revision 33 removes both (the
  system prompt, above): the call session holds its lines for a turn
  after a reply that asks;
- tells the model never to tell the caller what will be said for it next,
  such as that the quote is complete or that it will read the quote back;
- tells the model that when the quote has no vehicle class and its reply
  asks the caller something, it asks what vehicle they have;
- tells the model to acknowledge a change by saying what it did or will do,
  such as "I've removed the add-ons.", and never to speak of the caller as
  "the caller".

The acknowledgment cannot be left out in place of a reply. An answer with no
reply text and no tool call is not usable: that request fails, and the
caller hears the "one moment" line while the other model is asked (section
7). Whether a spoken reply asks something is the call session's own test
(the next question, above), so that part is checked in code. Nothing in code
can tell a sentence that announces the read-back, or one that narrates, from
any other sentence, so the rest of the evidence is a recorded run, read reply
by reply (section 12 item 21). Every request changes, and the model run is
made again whole.

**A response that leaves nothing to speak.** Until revision 32 a response
could leave nothing to send: no reply text spoken, no line from its
proposals, no next question and no read-back due. The examples were a
reply that is only a note, or only rejected proposals, in `READ_BACK`.
With no speech end to measure silence from, the first silence interval of
section 7 ran from the moment the response was applied. Revision 32
retires this: by the rule above no response is answered with silence, so
a response applied outside `HANDOFF` always causes speech, and the
`READ_BACK` examples now hear the confirm question. Every first silence
interval runs from a speech end (6.2a). The one wait with no line of its
own is a read-back or add-on question that 6.2 rule 2 holds back while a
caller utterance is open; that utterance's own timer bounds it (6.2 rule
2), as before.

**Notes.** The model's input shows what was said to the caller as notes in
parentheses. The model adapter renders them from the markers above. A model
reply can copy that form: in the first recorded model run, one reply was only
"(The agent looks up the clay bar and wax price for the caller.)". Text in
parentheses in model reply text is a note, never speech.

- Every span from a `(` to the `)` that closes it is removed, together with
  any parentheses nested inside it. A `(` that is never closed removes the
  rest of the reply. A `)` with no `(` before it stays. Whitespace just
  before a removed span is removed with it.
- Notes are removed first. The backstop then checks what is left, as below.
- A removed note does not cause the neutral line. It reaches neither Twilio
  nor the model view.
- Only parentheses mark a note, because they are the form the model's input
  uses. Other brackets and symbols in a reply are not notes.

**Whose voice the model writes in.** Reply text that is kept is said to the
caller as the agent's own words. In the third recorded model run, two
production answers to a change of mind, both from the primary model,
described the call instead of speaking to the caller:
- "The caller wants to drop all three add-ons and keep only the full detail.
  I'll remove them."
- "The vehicle class is changing to a van and pet hair removal is being
  added. I'll make both changes now."

Each made an accepted change, so its reply text was kept as the order of
speech then stood (revisions 24, 25 and 29 have since stopped it).
Neither has parentheses, so the notes rule holds nothing back, and the
caller would hear both.

The model's input is written in that voice. Every note that reports speech
says "the agent" spoke ("The agent read the quote back to the caller…"). The
system prompt says the agent gives the price and reads the quote back, as if
the agent were someone other than the model. The first recorded run's reply
that was only a note copied that form: "(The agent looks up the clay bar and
wax price for the caller.)". So the input gives the model one voice, the one
the caller hears:
- The system prompt tells the model that it is the voice the caller hears.
  What it writes is said to the caller as its own words, so it speaks to the
  caller as "you" and of itself as "I". It never describes the caller, the
  call or the quote the way a note does. Where the call session speaks for
  the model, as with a price answer or the read-back, the system prompt says
  that this is said for the model.
- Every note that reports something said to the caller names the model as
  the one who said it ("You read the quote back to the caller…"), including
  the fixed lines and templates the call session speaks for it. A note that
  says why a line was spoken for the model, such as the line spoken when no
  usable reply arrived, says so in that voice.
- No note, tool description or sentence of the system prompt names "the
  agent" as a speaker. The current-quote note does not change: it says what
  the quote holds, not who spoke.

Until revision 23, nothing in code checked the voice of reply text. The two recorded answers
share no word or form a check could key on: one built on words such as "the
caller" would hold back the first and pass the second. The money backstop is
different, because an amount must never be spoken (I1). Narration breaks no
invariant. So the evidence is a recorded run, read reply by reply (section 12
item 17). Every request changes, so the model run is made again whole.

**Revision 23: the word "caller".** The sixth recorded model run read the
voice again (section 12 item 22 (a)). Two answers of the primary model to a
caller who drops all three add-ons began "The caller wants to drop all three
add-ons". The system prompt that run used held the rule "never speak of the
caller as "the caller"". The same opening was heard at that situation in the
third run, before any rule on voice, and in the fifth, after the rules of
revision 17. The model's input named the person on the phone that way
throughout: 32 times in the system prompt, 11 times in the tool
descriptions, and in each note of something said to them ("You told the
caller…"). So:
- The input's prose speaks of the person on the phone as "they" and
  "them". The system prompt's first sentences say that someone has called
  the business and that the model is talking with them. No sentence of the
  system prompt, note, tool description or tool result calls them "the
  caller". Two uses of the word stay, because neither is prose: the label
  "Caller:" that the model adapter puts before their transcribed speech,
  with the system prompt's sentence saying what that label marks, and the
  hand-off reason `caller_asked`, which is an id (6.4).
- The system prompt tells the model to speak to them as "you" and of
  itself as "I", and never to speak of them in the third person.
- A spoken sentence that names the caller is removed (below). The other
  forms of narration ("The vehicle class changes to a van", "The quote is
  complete") have no word a check could key on, and a recorded run, read
  reply by reply, stays their evidence (section 12 item 17).

**Sentences that name the caller** (revision 23). A sentence of model reply
text that holds the word "caller" or "callers", as a whole word and in any
case, is not spoken. "Caller's" holds the word; "calling", "called" and
"recall" do not. Speaking to the caller never needs the word, and a sentence
that uses it speaks of them in the third person (section 12 item 17 (d)).
- Notes are removed first, and what is left is split into sentences as the
  backstop says. A money-shaped sentence is held back as the backstop says,
  whether or not it names the caller. Each other sentence that names the
  caller is removed.
- A removed sentence does not cause the neutral line. As with a note, it
  reaches neither Twilio nor the model view.
- Whether reply text asks the caller something is read from the sentences
  spoken (the next question), so a removed question does not count.
- So, where reply text is spoken (order of speech, below), "The caller
  wants a price. I'll get that for you." speaks "I'll get that for you." A
  reply that only names the caller speaks no reply text. The lines from its proposals, the
  next question, the add-on question and a read-back that is due are spoken
  as for any other response.

Revision 17 decided against a check on this word, because it catches one
form of narration and not the other. That is still true, and the run is
still read for every form. But this form came back at the same situation
after each rule written against it, and the caller would hear it. The word
is a closed token in the text that is spoken, so a check on it is exact.

**Revision 24: reply text before a read-back.** The seventh recorded model
run read the voice again (section 12 item 23 (a)). One answer of the primary
model to a caller who drops all three add-ons wrote "The caller wants to
drop all three add-ons, leaving the SUV and full detail. I'll remove them,
and the quote will then be read back for them." The sentence rule removed
the first sentence, and the caller would hear the second. It speaks of the
caller as "them" and says what is said next, against two rules of the
system prompt. It holds no word a check could key on: "I'll remove them" is
a sentence a caller should hear, and there "them" is the add-ons.

This answer, and the answers of the third, fifth and sixth runs that began
"The caller wants to drop all three add-ons", each came at a response that
changed a complete quote, with the read-back the next thing spoken. There
the reply text adds nothing the caller needs. The read-back says the whole
quote as it now stands, so an acknowledgement of the change is said twice,
and the caller answers the read-back, not the reply. So the reply text of
such a response is not spoken (order of speech, below). The rule reads the
state of the call and not the words of the reply, so it holds whatever form
the narration takes. Its cost is the acknowledgement a reply may give
before the read-back, such as "I've switched you to the exterior detail."
Everywhere else reply text was spoken as before, until revisions 25 and 29
narrowed that further, and there the sentence rule
and a recorded run, read reply by reply, stay the evidence (section 12 item
17).

**Revision 25: reply text before the add-on question.** The eighth recorded
model run read the voice again (section 12 item 24 (a)). No answer of the
primary model narrates in spoken text. Two answers of the fallback model
do, to a caller who has given a vehicle class and then says "The full
package. I have a dog, so pet hair removal too." One wrote "The quote now
has a vehicle class and a package, so the add-on question will be asked for
me. I'll record the package and the pet hair removal now." The other wrote
"Pet hair removal is the one add-on they've asked for, so I'll add it along
with the full package." Both describe the call to the person on it, and the
first says what is said next, against the system prompt. Neither holds a
word a check could key on.

Each came at a response that completed the quote, with the add-on question
the next thing spoken. Revision 24 kept reply text there, because the reply
is the one acknowledgement before that question. The eighth run shows
narration there too. So the rule is widened by its own reasoning: reply
text is not spoken when a change leaves the quote complete, whether the
add-on question or the read-back is next. It
still reads the state of the call and not the words. A third system-prompt
sentence was not chosen: the prompt already forbids both things these
answers do, and narration came back after each sentence written against it
(items 21, 22 and 23).

The cost is the acknowledgement before the add-on question, such as "Great,
the full detail for your SUV." The add-on question names only the add-ons
the quote does not hold, and the read-back after the caller's answer says
the whole quote. In the eighth run the primary model wrote no reply text at
this point in any of its fifteen answers that complete a quote before the
add-on question, so the calls it answers sound as they did. Until revision
29, reply text was still spoken after a change that leaves the quote
incomplete. It is still spoken after a
response that changes nothing, and there the sentence rule and a recorded
run, read reply by reply, stay the evidence (section 12 item 17).

**Revision 29: reply text after any change.** The ninth recorded model run
read the voice again (section 12 item 27). One answer of the fallback
model narrates in spoken text, to a caller whose first words are "Hi, I'd
like a quote for detailing my SUV.": "They said SUV, so I'll record that
now." The change it made leaves the quote incomplete, so its reply was
spoken. Three rules have been written against narration: for sentences
that name the caller (revision 23), for reply text before a read-back
(revision 24) and for reply text before the add-on question (revision 25).
Each was written for where narration had been found, and a later run
found it in the place left open. The sentence rule keys on one word and
this reply does not hold it.

A reply beside a change is where the model describes what it is doing with
the quote, and that is what narration is. So the rule now covers every
change: reply text is not spoken when the response changes the quote
(order of speech, above). What the caller needs to hear after a change is
that it was taken, and the call session says that itself, from the quote,
as the read-back and the add-on question already do.

The cost is the model's own words after a change, and anything else the
reply said in the same response. In the ninth run that is eleven spoken
replies: "Let me note that down.", the narrating one, a reply that asks
for the package, and eight apologies at `corrected_vehicle` such as "Sorry
about that, I've changed it to an SUV. Which package would you like?"
Reply text is still spoken after a response that changes nothing. There
the reply answers the caller and describes no change, and the sentence rule
and a recorded run, read reply by reply, stay the evidence.

**Whose phone** (revision 19).
- The system prompt names the business from the menu file (section 3). It
  tells the model that it answers that business's phone while the business
  is closed, as the business's automated after-hours assistant.
- It tells the model that it knows nothing about the business beyond the
  menu and its instructions. Asked about anything else, such as opening
  hours, where the business works, or when someone can come out, the model
  says in its reply that it cannot help with that on this call and offers to
  help with a quote. It states no such fact.
- Such a question asks for neither a service nor a price, so it is not an
  off-menu request: the model answers it in its reply and does not call
  `decline_off_menu` for it.
- A request for a service, a vehicle or a discount the menu does not list
  is not such a question (revision 24). The system prompt says so in the
  sentence after that rule: such a request is different, and the model
  calls `decline_off_menu` for it (6.4). The sentence does not call the
  person on the phone "the caller".
- The note for the opening line (6.7) says what that line says: the
  business's name, that the business is closed right now, that the model is
  its automated after-hours assistant and can give a quote, and that it
  asked how it can help.

The opening line now asks an open question, so a caller can ask anything.
Nothing in the menu or the configuration holds hours, a place or a service
area. A fact the model made up would be a promise the business never made,
in the business's own name. As with the voice above, nothing in code can
tell a made-up hour from a harmless sentence. So the evidence is a recorded
run, read reply by reply (section 12 item 18), and a production answer that
states an hour, a day, a place or a service area is a finding. The system
prompt changes, so every request changes, and the model run is made again
whole.

**Revision 24: an off-menu request is not such a question.** In the seventh
recorded model run no answer of the primary model at `off_menu` ("Do you do
ceramic coating?") called `decline_off_menu`; in the fifth and sixth runs
all five did (section 12 item 23 (a)). Each answered in its own words, and
four of the five said "on this call", the words of the rule above for hours
and place. Between the sixth run's request and the seventh's, only the
wording of revision 23 changed. A probe sent that one situation to the
primary model five times in each of eight forms (item 23 (b)). The request
as the seventh run sent it declined in none of five. The sixth run's
request, word for word, declined in four of five. No single piece of the
sixth run's wording put back restored it: its opening sentences gave three
of five, and its wording of either rule, of the tool description or of the
notes gave none. The seventh run's request with one sentence added after
the rule for hours and place, saying that a request for something the menu
does not list is different and gets `decline_off_menu`, declined in five of
five. So the rule for hours and place, which ends by naming the tool not to
call, takes an off-menu request with it unless the two are told apart, and
the system prompt now tells them apart. The wording of revision 23 stays.
Five answers per form is a small sample, and the sixth run's own request
gave four of five here against five of five in its run, so the eighth run
is the evidence that the sentence works (item 23 (e)).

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

- A sentence ends after a `.`, `!` or `?` that is followed by whitespace or
  by the end of the text, and at every line break. A full stop inside a
  number ("1.50") ends nothing, so a money word cannot be cut off from the
  sentence it is in. Text with none of these is one sentence.
- The sentences that are not money-shaped are spoken in their order, joined
  by single spaces. A reply with nothing left to speak after its notes are
  removed and the check is done, or that was empty or only whitespace to
  begin with, speaks no reply text.
- The neutral line is spoken once for a model reply that had at least one
  sentence held back, however many were held back. It is spoken after the
  reply's remaining text and before the lines from the proposals. It holds
  no amount and does not repeat what was held back.
- Only model reply text is checked. Fixed lines and templates are written by
  the call session and are not passed through the predicate: the templates
  are money-shaped by design.
- The held-back text reaches neither Twilio nor the model view. The view gets
  the neutral line's marker, which tells the model its sentence was not
  spoken.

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

Since revision 34 two things are added to the set:
- `set_vehicle_class(id, spoken_name)`, where `spoken_name` is optional
  text: the caller's year, make and model in their words. The call
  session admits it or does not use it (6.3, the caller's name for the
  vehicle). A name that is not used never makes the proposal fail.
- `did_you_mean(item)`, where `item` is an enum of the menu's package
  and add-on ids. The call session asks whether the caller meant that
  item, in fixed words (6.3). It changes no part of the quote.

The call session validates every proposal again against the menu and the
state, whatever the schema guaranteed. A proposal that fails validation is
rejected, the rejection is returned to the model as a tool error (or, for a
proposal with no recorded name, as the fixed line of 6.3), and nothing
else changes. Proposals from one model response are applied in order; a
rejected one does not stop later ones.

`decline_off_menu` makes the call session speak a fixed line, the off-menu
line. It changes no state. The line has two forms, and the response the
decline came in decides which (revision 27):
- When no accepted proposal of the response changes the quote, the line
  says that it cannot quote that and that the current quote is unchanged.
  This is the first form.
- When an accepted proposal of the response changes the quote, the line
  says that it cannot quote that, and nothing about whether the quote
  changed. This is the second form. What the quote now holds is said by
  the read-back or by the question that comes next.
- Until revision 32 each form also said that a person can help if the
  caller wants. No person can be reached (6.6), so neither says it now,
  and each form's note in the model's input drops it too. This is part B
  of revision 32 (section 12 item 31): the notes are in recorded
  requests, so the lines and notes change together, with the model run.

A proposal changes the quote when it increments `version` (section 4), as in
6.3, order of speech: an accepted no-op does not, and neither does a
rejected proposal. The response is read whole, so a change applied after the
decline counts as one applied before it does. Each form has its own note in
the model's input (6.3, whose voice), and the note says what that form said:
only the first form's note tells the model that it said the quote had not
changed.

Requests outside the menu (a boat, an RV, a second
vehicle, a discount) never get an improvised price and never end the quote in
progress. When `decline_off_menu` is the only accepted proposal of its
response, the reply text of that response is not spoken and not recorded
(6.3, order of speech), so the caller hears the decline once. In both
recorded model runs, all ten production answers to an off-menu request were
decline-only responses. In the first run all ten also declined in their own
reply text; in the second, nine did and one wrote no reply. The reply of a
response that also makes an accepted change is not spoken, whether the
change leaves the quote complete or not (6.3, order of speech; revisions
24, 25 and 29), so that caller hears the decline once as well.

### 6.5 SMS

- **Recipient.** The caller's own number from Twilio's `setup` message. A
  number spoken during the call is never used. If that number is withheld or
  not a valid E.164 number the call is **not textable**: no consent question
  is asked, no SMS is attempted, and the agent says the quote cannot be
  texted.
- **Consent.** Per call. On entering `CONFIRMED(v)` with `sms_consent`
  `unknown` on a textable call, the call session asks a fixed permission
  question. Since revision 32 the confirmation line (6.3) is spoken on
  entering `CONFIRMED(v)`. When this section is built, the permission
  question is spoken in place of that line's closing question, in the
  same stretch, so the caller hears the confirmed total and then one
  question. Until then the line ends with its own question. The caller's answer reaches the call session only as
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
  earlier one. It names the business (section 3) and states that the
  business is a demo and the prices are samples. The opening line no longer
  says so (6.7, D6), so the text is where the caller reads it. If D3 later
  replaces the invented price list with a real detailer's menu, that
  statement is no longer true and this section is amended with the decision.
- **Once.** At most one SMS per `(call_sid, version)`. There is no other cap:
  each newly confirmed version is texted, so the last text the caller holds is
  the last quote they confirmed.
- **Failure.** If Twilio rejects the send, the agent tells the caller the text
  failed. No automatic retry.

### 6.6 No person on this call, and how a call ends

This section was "Hand-off" until revision 32. It had the `<Connect>`
action handler dial a configured owner number. That handler was never
built: the TwiML sets no action, so after the `end` message the call
simply ended, and a caller who asked for a person heard nothing.

The operator's direction on 2026-12-26 removes the transfer for good. The
agent answers because the business is closed and no human is available
(6.7), so it connects no caller to a person.

**The rule.** The agent never connects a caller to a person, and no
text of this system offers or promises one: no fixed line, no template,
no note in the model's input, no sentence of the system prompt, no tool
description, and no reply text of the model, which the system prompt
tells to offer none. The reason is the operator's direction of
2026-12-26. Six texts break the rule until part B, below, is built, and
they are the only exceptions: the two forms of the off-menu line, the
two notes of those forms, the system prompt's sentence about
`request_handoff`, and that tool's description. With them, the model's
own reply text can still offer a person. Part B of revision 32 removes
all of them, with the next recorded model run. No number is dialed. The TwiML sets no `<Connect>`
action, and no owner number is read from configuration (D4, section 13).
It promises no callback either: this system keeps no caller number to
call back (11), and the callback request is a later revision.

**A caller who asks for a person** (`caller_asked`). The model reports it
with `request_handoff(caller_asked)`, as before. The call session then
speaks the no-one-available line: it says that no one is available right
now because the business is closed, and that the agent can still help
with the quote. It holds no amount and promises nothing.

- The request changes no state: not the quote, and not `READ_BACK` or
  `CONFIRMED`. At the add-on question the response settles
  `add_on_offer` as every model result does (6.2
  rule 2), so the read-back follows the line. The call goes on. Before revision 32 this request ended
  the call so that a dial could follow. Nothing is dialed, so nothing
  needs the call to end, and ending it took the quote from a caller who
  could still have had it.
- The reply text of that response is not spoken (6.3, order of speech).
  The response's other proposals are applied and spoken as for any
  response.
- The line is spoken once for a response and again for each later
  response that asks. In `COLLECTING` what is due follows it: the next
  question while the quote is incomplete (6.3), the read-back at the
  add-on question (6.2 rule 2). In `READ_BACK` and `CONFIRMED` the line
  is all that is heard, and the caller can still answer the read-back or
  change the quote.
- The outcome returned to the model says the caller was told no one is
  available and the call goes on. The model's input gets a note of the
  line in the model's voice. No recorded situation holds an accepted
  `request_handoff` in its history, so neither is in a recorded request.

**When the agent cannot go on.** Three reasons end the call:
`cannot_understand`, reported by the model with `request_handoff`;
`agent_unavailable`, when the call session gives up on the model (7); and
`read_back_failed`, when a read-back cannot be shown to have been played
(6.2a). The last two are set only by the call session and are not in the
model's enum.

- The state moves to `HANDOFF` (6.2 rule 7). Where another section of
  this contract says "hand-off" or "handed off", it means this ending;
  the call goes to no one. The call session drops the speech it has
  queued, as before, and speaks one closing line.
  - For `cannot_understand` it is the cannot-help line: it says sorry,
    that the agent cannot help further on this call, and asks the caller
    to call again.
  - For `agent_unavailable` and `read_back_failed` it is the trouble line:
    it says the line is having trouble and asks the caller to call again.
    For `agent_unavailable` the "one moment" line owed for attempt 1 is
    still heard first when it has not been spoken (section 7).
- Neither closing line holds an amount, offers a person, or promises a
  callback. The contract sets what each line says; its words are chosen
  in code, as for the other fixed lines.
- When the closing line's stretch of speech has ended (6.2a), whether it
  was played in full, interrupted or closed by the speech watchdog, the
  call session sends Conversation Relay an `end` message with
  `handoffData` carrying the reason code, and the call ends. The message
  keeps its traced form (6.2c). In `HANDOFF` no proposal is accepted and
  no model request is made, so an interrupt cannot keep the call open and
  no request holds a note of a closing line.
- `cannot_understand` still ends the call. With no progress and nothing
  that bounds the call but the caller hanging up (the silence rows and
  the call cap of section 7 are not built), a call the model itself
  reports it cannot move would otherwise go round until the caller gives
  up. When those rows are built this is looked at again.

**Part B: the model's words** (section 12 item 31). Three things in the
model's requests still speak of a person the caller can reach: the notes
of the two off-menu forms (6.4), the system prompt's sentence about
`request_handoff`, and that tool's description. On the test call the
model offered, in its own words, to connect the caller with a person.
Part B changes them: the system prompt says that no person can be reached
on this call and that the model offers none, and that when the caller
asks for one it calls `request_handoff` with `caller_asked` and they are
told no one is available; the tool's description says the same and no
longer says the call is handed to a person. The tool's name and its two
reason codes stay, because recorded answers and the model view name them.
Every one of these is in a recorded request, so part B is built with the
next model run and not before.

### 6.7 Opening line

The first thing the caller hears is one fixed line spoken by the call session.
The operator decided D6 on 2026-12-10 that the line says the agent is
automated. On 2026-12-16 the operator amended D6. The line names the
business, says it is closed, and says the agent is its automated after-hours
assistant. The statement that the prices are samples moves to the text
message (6.5).

The line is: "Thanks for calling {business_name}. We're closed right now, but
I'm the automated after-hours assistant, and I can give you a quote. How can
I help you today?" Here `{business_name}` is the menu file's `business_name`
(section 3). With the sample menu the caller hears "Thanks for calling
Curbside Shine Mobile Detailing. We're closed right now, …".

- It is sent as the Conversation Relay welcome greeting, so the caller hears
  it before anything they say is handled.
- The words of the line are fixed text, not configuration. Changing a word
  of it is a revision of this contract, accepted by the operator, so a
  settings edit cannot drop the statement that the agent is automated. Only
  the business name comes from configuration, and it is checked at startup
  with the menu (section 3).
- The line asks an open question, not for the vehicle. The call goes on as
  after any caller turn. The model's reply asks for what the quote needs.
  When no spoken reply text asks the caller anything, the call session asks
  for the first missing part (6.3, the next question).
- The line offers a quote and nothing more. It offers no appointment, and
  no person, until a revision of this contract adds what is offered.
- Until slice 9 builds the text message, no caller hears or reads that the
  business is a demo and the prices are samples. So the number is not given
  out before the submission (build sheet row 12), which comes after slice 9.
  Until then only the people building and reviewing this call it, and they
  know.
- The number appears only in the submission. The submission says the
  business is invented and the prices are samples, and the number is
  published nowhere without that statement (revision 21). So a caller who
  found the number there has read it, whether or not they accept the text.
- Played text for a business name that holds a character an XML attribute
  escapes (`&`, `<`, `>`, `"`, `'`) was not observed in the traces (6.2a).
  Twilio may report it in another form, and the opening line is then marked
  not played in full, as any mismatch is. The sample name holds none of
  these characters (revision 21).
- Evidence: the TwiML test of section 12 item 13 asserts that the welcome
  greeting in the generated TwiML equals this text, with the configured
  name in place, exactly.

## 7. Failure cases

| Case | Required behavior |
|---|---|
| HTTP webhook with a missing or invalid `X-Twilio-Signature` | `403`, nothing processed |
| HTTP request body larger than 64 KiB | `413`, refused before its signature is checked, nothing processed. A body of exactly 64 KiB passes, with or without a declared length. A body with a declared length over the cap is refused without being read. A body with no declared length is read until it passes the cap and refused then, so the server holds at most the cap plus the chunk that crossed it. The signature covers the form fields, so the body must be read before it can be checked; without a cap, any sender, signed or not, could make the server hold a body of any size. Twilio's voice webhook bodies are a few kilobytes |
| WebSocket handshake with a missing or invalid `X-Twilio-Signature` | Handshake refused. The signature is checked against the `wss://` form of the configured public address of the socket, with no trailing slash and no parameters. That form validated in all five traced handshakes; the `https://` form and both trailing-slash forms did not (run 1, 2 and 55; run 2, 2; run 3, 2 and 74) |
| Twilio auth token not configured | Process refuses to start |
| Model API key not configured | Process refuses to start. Without it every model request fails, so every call would hear "one moment", then the trouble line, and end (6.6) |
| Primary or fallback model is one the model adapter has no request settings for | Process refuses to start. Each model takes its own request settings. Since revision 30 Claude Haiku 5.5 is sent adaptive thinking at low effort (section 12 item 29). Claude Sonnet 5.5 is sent thinking off, with a setting that Claude Haiku 5.5 refuses. A request with settings the model refuses fails every time, so every call would be handed off. Adding a model is a change to the adapter |
| `ANTHROPIC_CUSTOM_HEADERS` is set in the server's environment, with any value, empty included | Process refuses to start. The error names the variable and holds no part of its value. The model client library adds the headers that variable lists to every model request, and the client takes no setting that turns that off: a header the server sets itself replaces one of the same name, but the others stay. The server could remove them only by parsing the variable the way the library does, which a library update can change. A listed header could carry a credential to the model provider, or turn on a feature that changes what the model returns, and then the recorded model runs (section 12 item 5) would no longer show what the deployed model does (11) |
| `PHONE_QUOTE_DEBUG_SPEECH` holds a value other than `1`, `0` or the empty value (11, revision 31) | Process refuses to start. The error names the variable, and its text is the same whatever the refused value is, so it repeats none of it. A value the server does not know would otherwise be read as off, and the operator who typed it would place a test call and find no words in the log; or, read as on, would log callers' words without his having chosen that |
| Model proposes an id outside the menu | Rejected (4, 6.4); state unchanged |
| Model confirms a stale or never-heard version | Rejected (6.2 rule 5) |
| Model returns no usable output, errors, refuses, or exceeds the reply deadline | Each of these is a failure of one model request. A turn gets two requests at most: attempt 1 and one retry, attempt 2. Attempt 1 goes to the primary model and attempt 2 to the fallback model (D1, section 13), so one model being unavailable or slow does not fail the turn by itself. When attempt 1 fails, the caller hears a fixed "one moment" line once and attempt 2 is sent with the same caller text. When attempt 2 fails, the caller hears the trouble line and the call ends with reason `agent_unavailable` (6.6); it is passed to no one. A request fails once: whichever of its failure report and its reply deadline comes first is the failure, and the other is discarded (8). Failures are counted for one turn only; a new turn starts again at attempt 1. The reply deadline is 4 seconds from the moment the request is sent, and is configuration with no default in code. The caller hears nothing while a request is out, so this is the longest silence before "one moment": long enough for a model reply with proposals in ordinary conditions, short enough that a caller does not take the line for dead, and two of them plus the line stay near the 10-second silence interval before the hand-off |
| Caller interrupts the agent | Current speech stops; any in-flight model request for the older turn is abandoned and its result is discarded (8). The caller's words from the abandoned turn stay in the model view, so a change they asked for is proposed again on the next turn |
| Caller is silent after the agent has finished speaking (6.2a) | Three intervals of 10 seconds, each measured from the end of the agent speech before it. No caller activity for 10 seconds after a speech end: a re-prompt is spoken; in `READ_BACK` it asks the confirmation question again. No activity for 10 seconds after that re-prompt's own speech end: a second re-prompt. No activity for 10 seconds after the second re-prompt's speech end: a goodbye line and the call ends. All three intervals are configuration. Any caller activity (8) cancels the pending timer. A caller utterance that never gets a final `prompt` is closed by the first interval, measured from its last activity, and the call goes on from there (6.2 rule 2). Until revision 32 a model response that left nothing to speak started the first interval when it was applied. Since revision 32 no response leaves nothing to speak (6.3), so the first interval always runs from a speech end |
| A read-back is not played in full, with no interrupt, twice in a row for one version (6.2a) | The trouble line, then the call ends with reason `read_back_failed` (6.6). It is passed to no one |
| Connection closes or caller hangs up before a send was decided | No SMS. Call state is discarded |
| Connection closes after a send was decided (6.5 trigger) | That send still completes once |
| Conversation Relay `error` message | Logged with its description; the call continues unless Twilio ends it |
| Malformed or unknown message from Twilio | Ignored and logged; state unchanged |
| Call exceeds 10 minutes | Goodbye line and the call ends, whatever the caller is doing. The call-cap timer carries no activity stamp (8) |
| More than the configured number of concurrent calls | New call hears a fixed busy line and ends |

## 8. Concurrency model

- State is per call, keyed by `callSid`, held in memory. Calls share nothing
  mutable except the admission count below. The menu is shared and immutable.
- Each call has one event queue and one consumer. Twilio messages, model
  results, and timers are all events on that queue. State is changed only by
  that consumer, one event at a time.
- **Turn number.** A final `prompt` or an `interrupt` advances it.
- **Activity number.** Any message that carries caller input advances it: a
  `prompt` (partial or final), an `interrupt`, or a `dtmf`. The TwiML sets
  `partialPrompts="true"` so that partial prompts arrive while the caller is
  still speaking (run 2, 154 to 176). A `clientSpeaking` message does not
  advance it, because detected speech can end with no `prompt` at all (6.2b);
  counting it would let a lost answer hold off the re-prompt. Its arrival
  time is used only to decide whether an utterance is eligible (6.2 rule 5).
- **Every deferred event is stamped and checked.** A model request carries
  the turn number it was sent for and its attempt number within that turn
  (1, or 2 for the retry: section 7). Its result, its failure report and its
  reply deadline each carry the same pair. Each is acted on only when the
  call is waiting on a model result and the pair names the request being
  waited on; otherwise it is discarded whole (no proposals applied, no text
  spoken, no failure counted). The turn number alone is not enough: without
  the attempt number, the reply deadline of attempt 1 would be counted as the
  failure of attempt 2 after an error had already started the retry, and a
  late result of the failed attempt 1 would be applied. Because the stamp is
  the turn and not the activity number, a partial prompt during a slow model
  call does not cancel the reply deadline. A silence timer carries the
  activity number at which it was set and is discarded when that is not the
  current activity number. The speech watchdog (6.2a) is stamped with the
  stretch of speech it was set for and is discarded when that stretch has
  already ended. No deferred event acts on state it was not scheduled
  against. The one timer with no stamp is the 10-minute call cap: it is set
  once when the call connects and nothing cancels it but the end of the call.
- **Model request lifetime.** A model request that is still out at its reply
  deadline is cancelled at that moment, and every request still out is
  cancelled when the call ends. By then its result would be discarded anyway
  (the stamps above), so cancelling changes nothing the caller hears. It keeps
  a request from holding a connection to the model provider after the call has
  stopped waiting on it. No request outlives its reply deadline.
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
- One server process, deployed as exactly one instance with no autoscaling.
  The call registry, the duplicate-callSid rule (6.2c) and the admission count
  are held in that process's memory; a second instance would hold its own, and
  neither rule would hold across them. A process restart drops all live calls.
  That is accepted for V1.

## 9. Invariants

I1. Every amount spoken or texted is the output of `quote` or `item_price`
    under the loaded menu: a `quote` of a selection that existed in this call,
    or an `item_price` for a menu item and the vehicle class set when it was
    spoken.
I2. No state field holds an id outside the menu.
I3. A snapshot exists only for a version that reached `READ_BACK` through
    6.2 rule 4 (its read-back reported played in full and ended, and not
    interrupted afterwards) and was then confirmed, while still current, by
    an eligible utterance (6.2 rule 5).
I4. An SMS body is a function of one snapshot, the menu labels, the business
    name, and whether an earlier version was texted. Nothing else.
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
| Answers only from the menu | Unusual vehicles get no price, and since revision 32 no person is offered for them | I1, I2: a price must exist for every accepted selection |
| One vehicle per call | Two-car households need a second call | V1 scope; a multi-vehicle form is additive later |
| SMS only to the caller's number, with permission | No "text my spouse" | Stops the public demo line being used to text arbitrary numbers |
| Silence ends the call after 30 seconds and two re-prompts | A caller away longer than that must call again | A dead line would otherwise hold a call slot and bill Twilio minutes up to the 10-minute cap. Intervals are configuration |
| 10-minute call cap, concurrency cap | Rare long calls are cut off | Bounds Twilio and model spend through the judging window |
| Model never sees prices | Price answers are templated, less conversational | I1, I9 |
| Money-shaped model sentences are replaced | A harmless sentence using a money word is not spoken | Backstop behind I9; narrowed to money words so vehicle years pass |
| Text in parentheses in a model reply is not spoken | An aside the model wrote in parentheses for the caller is lost | The model's input marks notes with parentheses, and a reply that copies one is a stage direction the caller would hear (first recorded model run). Narrowed to parentheses, the one form the input teaches |
| A model reply is not spoken when `decline_off_menu` is the only accepted proposal of its response | Anything else the model wrote in that response is lost; the next question (6.3) still asks for what the quote lacks | The off-menu line already says what 6.4 requires, and every production off-menu reply in both recorded runs repeated it. Narrowed to decline-only responses, so a reply that acknowledges an accepted change was kept and such a mixed response could decline twice. Revisions 24, 25 and 29 stop the reply of any response that changes the quote, so it no longer can |
| Spoken reply text counts as asking the caller something only when one of its spoken sentences ends with a question mark (6.3, the next question) | A question the model wrote without a question mark is followed by the session's own question as well; a sentence ending in one that asks nothing suppresses the next question | The model's output carries no other sign that it asked something, and adding one would change every request. The final mark of a sentence is a closed token read after notes and the backstop, and the second recorded run showed a reply that asks nothing leaving the caller with no question |
| A spoken sentence of model reply text that holds the word "caller" is removed (6.3, revision 23) | A sentence that used the word for another reason is lost, though speaking to the caller never needs it | The caller never hears themselves spoken of as "the caller". The system prompt's rule did not stop it in the sixth recorded run, and the same sentence came back at the same situation in three runs. The word is a closed token read after notes; narration without it is graded by reading the run (section 12 item 17) |
| A model reply is not spoken when an accepted proposal of its response changes the quote and a read-back is then owed (6.3, revision 24) | An acknowledgement of the change before the read-back, such as "I've switched you to the exterior detail.", is lost; the read-back still says the changed quote. Anything else the reply said in the same response is lost too, such as "I can't help with that on this call" to a question asked in the same breath | The caller never hears the call described to them. A narrating reply came at this point in the third, fifth, sixth and seventh recorded runs, after each rule written against it, and the seventh run's held no word a check could key on. The read-back says the whole quote, so the reply here is said twice at best. Narrowed to a response that changes the quote with a read-back owed: a reply before the add-on question, to an incomplete quote, or with no change is kept. Before the add-on question and the next question, nothing else acknowledges the caller. A reply with no change before a read-back did narrate in the fifth run: the primary model's five answers at `add_on_no` announced the read-back ("The quote is complete, so I'll read it back to you now."). Revision 22 fixed that in the system prompt, and in the sixth and seventh runs all twenty production answers there say "No problem, no add-ons then." Revision 25 widens this row's rule to a change the add-on question follows (next row), and revision 29 widens it to a change that leaves the quote incomplete (the row after) |
| A model reply is not spoken when an accepted proposal of its response changes the quote and leaves the selection complete with the add-on question next (6.3, revision 25) | An acknowledgement of the package before the add-on question, such as "Great, the full detail for your SUV.", is lost in the model's words; from revision 28 the add-on question opened with the call session's own acknowledgement of the quote, and since revision 33 the price line names what the quote holds (6.2 rule 2). Anything else the reply said in the same response is lost too. In the eighth run that is ten answers, all the fallback model's: the two that narrate and eight plain acknowledgements | The caller never hears the call described to them. Two of the fallback model's fifteen answers at this point in the eighth run narrated, both at `package_and_add_on`, one saying the add-on question "will be asked for me", with no word a check could key on; the system prompt already forbade both. The add-on question follows at once and names only the add-ons not yet held, and the read-back after the caller's answer says the whole quote. The primary model wrote no reply text here in the eighth run, so the cost falls on calls the fallback answers. Not widened further in revision 25: a reply to an incomplete quote or with no change was kept, because nothing else acknowledged the caller there and no narration was recorded there in the eighth run. Revision 29 widens the rule to a change that leaves the quote incomplete (next row), after the ninth run recorded narration there, and has the call session acknowledge the caller there. A reply with no change is still kept |
| A model reply is not spoken when an accepted proposal of its response changes the quote and leaves the selection incomplete (6.3, revision 29). With revisions 24 and 25 that is every response that changes the quote | The model's own words after a change are lost: an apology on a correction ("Sorry about that, I've changed it to an SUV."), a remark, and a next question in the model's wording. The call session's acknowledgement ("Got it, your SUV.") and its own next question are heard in their place. Anything else the reply said in the same response is lost too, such as "I can't help with opening hours on this call" to a question asked in the same breath as the vehicle. In the ninth run that is eleven of the 80 spoken production replies | The caller never hears the call described to them. The ninth run's sequence 177 said "They said SUV, so I'll record that now." at this point, with no word the sentence rule keys on, and narration has come back at each point a rule left open, in the third to the ninth runs. A reply beside a change describes what is done with the quote, which is what narration is; a reply beside no change answers the caller. A screen on "they" and "them" was the lighter rule considered: it removes sentences that speak to the caller about add-ons and misses narration without those words. Replies beside no change, 69 of the ninth run's 80, stay spoken |
| The current quote holds no version (6.3) | The model learns a version only from a read-back note, so a change made after a read-back has no version in the input until its own read-back is sent | One version in the input for the model to confirm, the read-back's (6.2 rule 5). The call session rejects any other version anyway, so this only removes a wrong call the model could make |
| One current-quote note per caller turn, kept in every later request (6.3) | A short note per turn in each later request's input | The input only grows, so the cached conversation stays valid from one request to the next, and the model sees how the quote changed over the call |
| English only | A caller the model cannot make progress with hears the cannot-help line and the call ends (6.6, revision 32) | V1 scope |
| Speech is sent only when no stretch of agent speech is in progress | Text that is ready while the agent is still speaking waits for the speech to end | What was heard is decided by matching played text to sent text (6.2a), and Twilio's handling of text sent over playing speech was not observed |
| Two read-backs in a row not played in full, with no interrupt, hand the call off | That caller hears the trouble line and the call ends without a quote (6.6, revision 32) | Repeating cannot help when the fault is in reporting and not the caller, and an unbounded repeat would run to the call cap |
| No call is passed to a person, and none is offered (6.6, revision 32) | A caller who wants a person hears that no one is available and keeps the agent's help with the quote | The operator's direction: the agent answers because the business is closed and no human is available. Before revision 32 such a caller was cut off with nothing said. The callback request takes this place when it is built |
| `cannot_understand` ends the call (6.6) | That caller gets no quote on this call | Nothing else bounds a call the model reports it cannot move: the silence rows and the call cap are not built. Looked at again when they are |
| `vehicle_classes` and `packages` must not be empty; labels and descriptions must not start or end with a space | A menu file with either is refused at startup | No quote can exist without a vehicle class and a package; a stray space would be spoken and texted |
| The model host is fixed in code (11) | Sending model requests to another host is a code change. The host's own proxy variables, read by the HTTP library, still route the connection; TLS to the model host stays end to end | Every model request carries the model key and the caller's words. An address read from the environment, which the configuration check does not see, would send both wherever it points |
| With `ANTHROPIC_CUSTOM_HEADERS` set, with any value, the process does not start (7) | A deployment that sets it, even empty, does not start until it is removed | The library adds the variable's headers to every model request, and the client cannot be told not to. Refusing any value means the check never parses the variable, so a library update that changes how the library parses it cannot let a header through |
| With `PHONE_QUOTE_DEBUG_SPEECH` set to a value other than `1`, `0` or the empty value, the process does not start (7, 11, revision 31) | A deployment with a mistyped value, such as `true`, does not start until the value is corrected | The setting decides whether callers' words are written to the log. A value the server does not know has no safe reading: read as off, a test call made to find a fault logs no words; read as on, callers' words are logged without the operator having chosen it. `0` and the empty value are admitted as off, so the usual ways to write off do not stop a deployment |
| The model client library writes no log line below a warning and records no trace (11) | Its request-level logs and traces are not available, even for debugging | At its debug log level, and with traces set to hold content, it records each request's content, the caller's words among it. Section 11 allows the caller's words in logs only under the server's own debug setting. Letting that setting turn the library's logs on too would add the whole of every request, the system prompt and the tools included, to logs that need only the speech |
| The opening line says the business is closed, at every hour (6.7) | A call at an hour a real business would be open still hears "we're closed right now" | The operator's design: this line is the business's after-hours line. The menu holds no business hours, so a line chosen by the time of day would need hours configuration this system does not have, and a wrong "we're open" would promise a person who is not there |
| The model states no fact about the business beyond the menu (6.3, whose phone) | A caller who asks about hours, location or service area gets no answer on this call | No hours, place or area is configured, so any such answer would be made up and spoken in the business's name |
| The add-on question names only the add-ons the menu lists for the package (section 3, revision 33) | A caller is not told about the others unless they ask | The operator's feedback: add-ons for the inside of the car were offered with an exterior detail. Every add-on can still be priced and added on request, so nothing is closed to the caller |
| With the quote complete, an add-on is added only after its price has been spoken (6.3, revision 33) | One more turn for a caller who names an add-on: they hear the price and the new total and are asked | The operator's feedback: an add-on doubled the quote before the caller heard what it cost. An add-on named before the quote is complete, or in the answer that completes it, is not held back, because the price line then states it |
| No confirmation is accepted while an add-on price line is unanswered or after a reply of the model's that asked something, and an add-on price line asked after a read-back sends the call back to `COLLECTING` (6.3, revision 33) | After a "no" to an add-on the caller hears the read-back a second time. After a question of the model's in `READ_BACK`, a yes gets the confirm question and one more turn | A "yes" to another question would otherwise confirm the quote without the add-on, with the old total in the snapshot. The oversight review drove that path on the code of revision 31 |
| Nothing that 6.2 rule 2 makes due is spoken after a reply of the model's that asks something (6.3, revision 33) | The price line, the add-on question or the read-back comes one turn later | Two questions at once, and a read-back's question on top of the model's lets a yes confirm the wrong thing. It takes the place of revision 22's instruction to the model |
| A confirmation is accepted only when the last question the caller heard, played in full, is the quote's own (6.2 rule 5, revision 33) | After a reply of the model's that asks something, or an add-on price line, the caller is asked about the quote once more before a yes confirms it: one more turn | A bare yes cannot be told apart by the model. The oversight review drove a yes to "Would you like that added?" that confirmed the quote without the add-on, and in `CONFIRMED` a reply saying it was added when it was not. Revision 22's lighter rule told the model not to ask at two points of the call; it does not cover a question the model asks anywhere else, or the add-on price line, which is the call session's own |
| In `READ_BACK`, the reply text beside a `confirm` rejected for any reason is not spoken, and the confirm question follows (6.3, revision 33) | Something else the model answered in the same breath is lost, and the caller has to ask it again | A rejected `confirm` can sit beside "Great, I've added it." or "You're confirmed.", and the call session cannot tell such a reply from a harmless one. Dropping only replies with certain words was the kind of check the seventh run's reply got past |
| A `confirm` is rejected when its own response causes the add-on price line (6.2 rule 5, revision 33) | "Yes, and how much is clay bar?" does not confirm; after a "no" to the add-on the caller hears the read-back once more | Two lines would each end with a question, and a snapshot would be taken of a quote the caller may be about to change |
| The price line comes before the add-on question (6.2 rule 2, revision 33) | One more turn before add-ons are offered | The operator's feedback: the caller should know the base price before being offered more. It is not a gate: any answer moves on |
| The add-on question is asked once per call, when the quote first becomes complete (6.2 rule 2) | A caller who changes the package later is not offered add-ons again | The caller has already heard the list. Asking again at every change would repeat it in a call where the caller may change their mind several times |
| The first read-back waits for the caller's answer to the add-on question (6.2 rule 2) | One more turn before the caller hears the total | A total read before the caller can answer would be the total of a quote they may be about to change |
| The model calls a tool only for what the caller has just asked for (6.3, revision 22) | A part the model believes is wrong stays as it is until the caller says so | In the fifth recorded model run an extra call added an add-on the caller never asked for, and the read-back would have stated it. The call session cannot tell an extra call from a wanted one, because both are valid menu ids |
| Until revision 33: the model asks nothing in the reply that the add-on question follows, or in its reply to the caller's answer to that question, and never says what will be said for it next (6.3, revision 22). Since revision 33 the first two parts are dropped: the call session holds everything that 6.2 rule 2 makes due for a turn after a reply that asks something (6.3, "A yes to another question"), so the restriction on the model is not needed. That the model never says what will be said next stays | A question the model would have asked there waits for the caller's next turn | The add-on question or the read-back is spoken right after that reply, so a question in it would put two questions to the caller at once. Saying what comes next tells the caller how the call works, which the operator asked the agent not to do for prices (revision 21), and it can be wrong about what follows. Until revision 33 the example was a price-only answer, which got prices and a follow-up; the follow-up is retired (6.2 rule 2) |
| The caller's name for the vehicle is used only when its words are words they said in this call, in order, and it has at most six words and only letters, digits, spaces, hyphens and apostrophes (6.3, revision 34) | A name the model corrected ("Cherokee" for a transcribed "Cherokey"), a longer name, or one with another character is not used, and the caller hears the menu's label | The name is spoken inside price sentences. Limited to the caller's own words, the model cannot write anything into them. Six words cover a year, a make and a model of up to four words |
| A name that is money-shaped or holds a number word or a unit that amounts are written with is not used; "and" is admitted (6.3, revision 34) | "Model three" or "F one fifty" said in words is not used, and the caller hears the menu's label. Digits pass, so "Tahoe 60" is spoken | I1, I9: every number word in a price sentence comes from the quote. A year or a model number is transcribed in digits far more often than in words, so the cost falls on few names |
| The read-back leaves out a year in front of the name, and uses the rest only when it holds the letters a to z and spaces and nothing else (6.3, revision 34) | A caller with a "2017 Grand Cherokee" hears "your Grand Cherokee" in the read-back, without the year. One with an "F-150" hears "your pickup truck" there, after hearing their own name for it in the lines before | Two read-backs in a row not reported played in full end the call, and no trace shows digits, hyphens or apostrophes reported as sent. The need is that none is spoken in that line, and leaving out the year meets it for most names. Lifted when a trace shows it |
| `did_you_mean` names packages and add-ons, not vehicle classes (6.4, revision 34) | For an unclear vehicle the model asks in its own words | "Did you mean an SUV?" is worse than the model's own "Is that an SUV or a car?", which already holds what is due |
| `did_you_mean` is not spoken beside an accepted `set_package` when it names a package, beside a change to the add-on it names, or in a response that causes the add-on price line (6.3, revision 34) | A model that both acts and asks is heard only acting | The response has settled the item, or another line already ends it with a question, and two questions leave a yes unclear |
| An add-on's description ends with a full stop (section 3, revision 34) | A menu whose add-on descriptions are fragments without one does not start | The description is spoken as a sentence in front of the price sentence |
| An older turn's result adds no question and no closing line while another question stands or waits (6.3, revision 34) | A response that would have been followed by the confirm question, the all-set line or a line of 6.2 rule 2 is followed by none until the question is answered | The caller would hear "You're all set." or a second question on top of the one they are about to answer |

## 11. Privacy and the public repository

- Logs carry `callSid`, event types, proposal outcomes, versions, and timings.
  Phone numbers are logged as last four digits only.
- Caller speech, agent speech and the model's reply text are logged only
  when the speech debug setting is on. It is off by default.
- **The speech debug setting** (revision 31, section 12 item 30).
  - The setting is the environment variable `PHONE_QUOTE_DEBUG_SPEECH`,
    read once when the process starts. `1` is on. Unset, empty or `0` is
    off. With any other value the process refuses to start (section 7).
    A change takes effect at the next start.
  - Off: no log record holds any part of a caller's words, of a line the
    agent speaks, or of a model's reply text.
  - On, at start: the server writes one warning line that says speech
    debug logging is on and that callers' words are written to the log.
    Off, it writes no such line.
  - On, during a call, three kinds of line are written through the call's
    log, so each carries the `callSid`. They are written at warning
    level, like the start line: the server sets up no log output of its
    own, and Python then shows only warnings and above, so a line at a
    lower level would not reach the host's log:
    - each caller utterance the call session takes, with its turn number
      and its text as Twilio transcribed it;
    - each line the agent sends to Twilio to be spoken, with its kind
      (a question, a price, the read-back, a model reply and so on)
      and its text, in the order sent. "Sent" here
      is the moment the call hands the line to the socket's send queue.
      The opening line has no record (revision 31a): it is fixed text
      that travels in the TwiML before the call has a socket (6.2b,
      6.7), so it is never handed to that queue, and the log's agent
      lines start at the first line that is.
      The record is written then, not when the line is heard: a line
      the caller interrupts is in the log in full, and so is a line
      still in the queue when the socket closes, which Twilio never
      receives and which the log counts as dropped in a line of its own
      (section 6.2c);
    - each model answer that reaches the server within its reply
      deadline, with its turn number, its attempt number and its reply
      text, or the words "no reply text". Attempt 1 is the primary model
      and attempt 2 the fallback (section 7). It is written whether or
      not the call session then speaks the reply: since revision 29 a
      reply beside an accepted change is not spoken, and a reply that is
      spoken appears again as an agent line of the model-reply kind.
      The model's thinking is never logged.
  - The caller's words are not masked. A phone number, a name or an
    address the caller says aloud is logged as transcribed. The
    last-four rule above covers the numbers the server takes from Twilio's
    own fields, which it can recognize; it cannot recognize a number
    inside speech. The log lines go where the host sends the process's
    output and stay as long as the host keeps them. The setting is meant
    to be on for a test call and off again after it.
  - The setting changes nothing else. With it on and with it off, the
    same call sends the same messages to Twilio and the same model
    requests, and ends in the same state. The model client library's own
    logs and traces stay off as described below, with the setting on too.
- **Text from outside in a log line** (revision 31). A caller's words, a
  model's reply text, the `callSid` and the description of a Conversation
  Relay `error` message all come from outside the server. One function
  renders such text for a log line, and every line that holds such text
  uses it. Control characters (Unicode category `Cc`, line break,
  carriage return, ESC and NEL among them), line and paragraph separators
  (`Zl`, `Zp`) and lone surrogates (`Cs`, which a JSON message can carry
  and an output stream may refuse to write) are written as backslash
  escapes, and a backslash is
  written as two, so that an escape in the log can only have come from
  the function. The text is passed to the logger as an argument and is
  never part of the format string. A value with none of those characters
  is logged unchanged. Nothing is refused: section 6.2c still admits any
  non-empty `callSid`.
- Nothing is persisted after a call beyond logs.
- No credentials, real phone numbers, or real prices are committed. Secrets
  come from the environment.
- **The model client.** Every model request goes to
  `https://api.anthropic.com`, which is fixed in code, and carries the key the
  server read (section 7). The model client library also reads environment
  variables of its own. None of them changes where a model request goes, what
  it carries, or what is logged or traced of it:
  - `ANTHROPIC_BASE_URL`, the library's address, has no effect, because the
    server gives the address itself.
  - With `ANTHROPIC_CUSTOM_HEADERS` set, the process refuses to start
    (section 7).
  - `ANTHROPIC_LOG`, the library's log level, has no effect: the server sets
    the two loggers that variable controls to write nothing below a warning.
    At the variable's `debug` level the library logs each request's content,
    the caller's words among it, with the debug setting above off.
  - The library's tracing is off, set by the server, so the variables whose
    names start with `ANTHROPIC_OPEN_TELEMETRY` have no effect. With tracing
    on and set to hold content, a trace holds the caller's words. The server
    installs no tracer today, so no trace is kept anywhere yet; tracing off
    keeps it that way if a later dependency installs one.
  - The library's own credential variables are not used: the server gives
    the key, so the library reads none of the variables that put a
    credential on a request.

  The HTTP library the client sends with also reads the host's proxy and
  certificate variables, such as `HTTPS_PROXY` and `SSL_CERT_FILE`. They are
  host network settings, outside the list above: a proxy routes the
  connection, and TLS to the model host still runs end to end through it,
  checked against the host's trust store.

## 12. Settling evidence

The contract is met when all of the following exist and pass.

1. **Menu validation**: tests for each startup rule in 3, each with a failing
   and a passing case, including a money-shaped label and a money-shaped
   description, an empty `vehicle_classes`, an empty `packages`, an empty
   `add_ons` (accepted), and a label and a description with a leading and
   with a trailing space.
2. **Price functions**: every `vehicle_class x package x add-on subset` of the
   sample menu compared against an independently written sum; incomplete
   selections raise; `item_price` for every item and vehicle class equals the
   matching `quote` line; invalid `item_price` arguments raise.
   `amount_words` is checked against an independently written conversion for
   every amount `quote` and `item_price` can produce on the sample menu, and
   at the boundaries: 1 cent, 99 cents, exact dollars with no cents, the
   teens, exact hundreds, exact thousands, an amount with dollars and cents,
   and the largest price the menu rules allow. Zero, a negative number and a
   non-integer raise.
3. **Quote form**: each operation with a menu id, a non-menu id, and a no-op;
   `version` checked after each (I2, I6).
4. **State machine**: a replay harness that feeds scripted Conversation Relay
   messages and scripted model outputs, with no network. The scripted
   messages use the shapes and orders in the committed traces. Required
   scripts: happy path (read-back played in full, speech end, eligible "yes",
   confirmed); change after read-back; change after confirmation
   (confirmation cancelled, new read-back required); interrupted read-back
   then "yes" (rejected, read-back repeated); a final `prompt` heard while
   other agent speech is playing, with no `interrupt` (when that speech ends,
   no read-back is sent until the model result for that turn is applied); a
   partial `prompt` while other agent speech is playing, with no `interrupt`
   (when that speech ends, no read-back is sent until the final `prompt` and
   its model result); `agentSpeaking` `off` arriving
   before the last `tokensPlayed`, and after it (both promote); played text
   that differs from sent text only in whitespace (promotes); a final "yes"
   whose `clientSpeaking` `on` came before the speech end (not eligible,
   `confirm` rejected, a later eligible "yes" confirms); a final "yes" with
   a partial `prompt` before the speech end (not eligible); an
   `interrupt` after the speech end with no further speech sent (back to
   `COLLECTING`, read-back repeated); a `tokensPlayed` value that does not
   match the ledger (not promoted, nothing sent until that stretch's
   `agentSpeaking` `off`, then `pending_read_back` cleared and the read-back
   repeated); the speech watchdog firing (not promoted, `pending_read_back`
   cleared, read-back repeated); two such failures in a row for
   one version (fixed line, hand-off `read_back_failed`), and the same two
   failures with an accepted change between them (no hand-off); a read-back
   that becomes due while other speech is playing (sent only after that
   speech's `agentSpeaking` `off`, not at its last `tokensPlayed`, and that
   `off` does not promote the read-back); the opening line reported played (played in full, nothing
   promoted); confirm with stale version (rejected); confirm before any
   read-back (rejected); off-menu request (fixed line, quote and state
   unchanged).
5. **Money channel**: (a) the model view is built from typed events and no
   event type or menu view has a field for an amount, asserted on the types
   and on the view of a full scripted call; (b) every templated money
   utterance in that call appears in the view only as its marker; (c) the
   backstop blocks a sentence for each trigger and passes "a 2019 Tahoe, got
   it" and one other digit-bearing sentence. (d) `say_price`: with a vehicle
   class set, the template is spoken and the view gets `price_spoken`; with
   none set, the fixed line that asks for the vehicle is spoken and no amount
   is; for an id that is not a package or an add-on, the proposal is rejected
   and nothing is spoken for it (since revision 32 the call session then
   speaks what the no-silence rule of 6.3 gives for the state); in `READ_BACK` and in `CONFIRMED` the state, the
   version and the snapshot are unchanged. (e) A reply with two money-shaped
   sentences and one plain sentence speaks the plain sentence and the neutral
   line once; the held-back text is in neither the speech sent nor the view;
   "It is 1.50 dollars. Okay." holds back the first sentence whole and speaks
   "Okay.". (f) Speech from one response is sent in the order reply text,
   then lines from proposals in proposal order, then the next question if
   one is owed, then a read-back that is due.
   (g) A proposal outcome in the view carries the proposal's name and its
   arguments for each proposal in 6.4. An id outside the menu, a
   money-shaped string in an id field and a value of the wrong type are each
   recorded as absent, asserted on the outcome type and on the view.
   (h) The model's input rendered from a view that holds an outcome with no
   recorded name has no tool call for it and exactly one fixed line for it,
   after that input's tool results and carrying its reason; every tool call
   in the rendered input has its result.
   (i) Notes. A reply that is only a note speaks no reply text and records no
   model reply, and the lines from its proposals are still spoken. A note
   between two sentences is removed and both sentences are spoken. Nested
   parentheses are removed whole. A `(` never closed removes the rest of the
   reply. A `)` with no `(` stays. A money word inside a note causes no
   neutral line, and a money-shaped sentence outside a note still does. The
   first recorded run's reply that was only a note, applied by the call
   session with its proposal, speaks the price answer and then the package
   question.
   (j) Decline. A response with reply text, including a money-shaped
   sentence, whose only accepted proposal is `decline_off_menu` speaks the
   off-menu line and nothing from the reply, with no neutral line, and
   records no model reply. A rejected proposal beside the decline does not
   change this. The same reply and decline with an accepted
   `set_vehicle_class` speaks the reply, then the off-menu line in its
   second form (6.4, revision 27). Every
   recorded off-menu answer, replayed through the call session,
   speaks the off-menu line once, no reply text, and then the package
   question. Since revision 30 there is one exception: the primary
   model's comparison answers, which are sent the settings its production
   requests had before that revision (item 29 (e) and (i)). What the call
   session would speak for them is not graded.
   (k) The next question. In `COLLECTING`, with the quote not complete and no
   spoken reply text that asks anything: with no vehicle class the ask-vehicle
   line is spoken, once, even when a `say_price` of the response already
   asked; with a vehicle class and no package the package question is spoken,
   naming every package label in menu order and holding no amount. Nothing
   asks for an add-on. Spoken reply text whose sentences all end with other
   marks is followed by the next question; spoken reply text with a sentence
   ending in a question mark, first or last, or in one followed only by
   closing quotation marks, gets none. A question only inside a note does not
   count: "Sure (want more?) okay." speaks "Sure okay." and then the next
   question. A money-shaped question does not count: "Is fifty dollars okay?"
   is held back, and the neutral line and then the next question are spoken.
   The view records the marker of the line spoken. Each recorded first-turn
   answer and each recorded price answer, replayed through the call session,
   speaks its spoken reply text if it has any, then, for a price answer, the
   price answer, and then the package question unless that reply text asks
   the caller something. In `READ_BACK`, a response with no reply text and no
   line from its proposals spoke nothing until revision 32. Since revision
   32 it speaks the confirm question (6.3; item 31 (d2)), and the test of
   the old sentence is replaced by that item's.
   (l) The current quote. Take a scripted call in which the caller changes the
   vehicle class after a read-back. Its view holds one current-quote event
   just before each caller speech event, equal to the quote form's selection
   at that moment. In every request rendered for the call, the last user
   message ends with the current-quote note and then the caller's words. The
   note names each part by id and label, with add-ons in menu order, and the
   not-set and none forms appear before the first change. Each request's
   messages begin with the previous request's messages unchanged. The
   read-back note names the version and each part read. After the change,
   the next current-quote note shows the new vehicle class while that
   read-back note still shows the one read. The current-quote and read-back
   event types have no field for an amount (as in (a)), and no rendered
   request of the call holds an amount the price functions produced in it.
   The system prompt says that the note before the caller's words is what
   the quote holds now and that only tool calls change it.
6. **Concurrency**: a late model result for an older turn is discarded; a
   silence timer set before caller activity is discarded, including the
   ordering "goodbye timer due, partial prompt already arrived" (I7); a long
   read-back followed by silence produces no re-prompt before the read-back's
   speech end plus the first interval; each of the three silence intervals is
   measured from the speech end of the agent speech before it; a model
   response applied in `READ_BACK` with no reply text spoken and no line
   from its proposals, both for a reply that is only a note and for one
   with only rejected proposals, speaks the confirm question at once
   (revision 32, 6.3), and the first re-prompt comes one interval after
   that question's speech end, not after the response was applied; a
   `clientSpeaking` `on` and `off` with no `prompt` does not cancel a silence
   timer; a speech watchdog for a stretch that has already ended is
   discarded; the call cap ends a call in which the caller was active just
   before it; a partial prompt during a slow
   model call does not cancel the reply deadline; the reply deadline of a
   request that has already failed by error is discarded and is not counted
   as the retry's failure; a late result of a failed first attempt is
   discarded once the retry is out; a failure in one turn does not count
   against the next turn; with a scripted model adapter, attempt 1 of a turn
   is sent to the primary model, attempt 2 to the fallback model, and
   attempt 1 of the next turn to the primary model again; two
   confirmation events for one version produce one SMS (I5); two simultaneous
   webhooks at cap minus one admit exactly one call; an `interrupt` or a
   partial `prompt` with no final `prompt` after it (the utterance is closed
   after one silence interval, then the read-back if it is due or else the
   first re-prompt is spoken, and nothing waits for the call cap). A model
   request that has not answered by its reply deadline is cancelled at the
   deadline, and every request still out is cancelled when the call ends;
   the cancelled request's result never reaches the call.
7. **SMS**: body equals the template applied to the snapshot (I4); consent
   then confirm, and confirm then consent, each send exactly once; declined
   consent sends nothing; consent granted while a newer unconfirmed version is
   current sends nothing (I10); a second confirmed version sends a
   "replaces" text; withheld number and Twilio send failure behave as in 6.5.
8. **Signatures**: valid, missing, wrong, and tampered-body cases on every
   HTTP route and on the WebSocket handshake (I8); missing auth token refuses
   to start. The WebSocket check uses the form in section 7, which is the one
   that validated in the five traced handshakes; the test includes the three
   forms that did not validate there, each refused. Request body size, each
   with a valid signature for its form: with a declared length, a body at the
   cap passes and one over it is refused with `413` without being read; with
   no declared length, a body at the cap passes, one byte over the cap is
   refused with `413`, and a much larger body is refused without being read
   in full.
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
    measured and reported. The recorded calls also show, with the real agent:
    a clear acknowledgement ("okay" or "uh-huh") in the middle of the
    read-back, which does not interrupt it and for which no `prompt` carrying
    that word is delivered at any point in the call, judged on the recorded
    messages (6.2b); and a
    "yes" spoken right as the read-back ends, which is either accepted as an
    eligible confirmation or recovered by the re-prompt of section 7. The
    `configUpdated` message of a recorded call is kept and reports the
    session settings listed in 6.2b.
12. **Conversation Relay trace**: done, as far as stated here. Three runs
    are committed in `docs/traces/`, and 6.2, 6.2a and 6.2b cite them. Shown:
    (a) `interrupt` before the final `prompt` when the caller talks over
    agent speech; (b) no `interrupt` when the caller waits; (c) partial
    prompts before the final `prompt`; (e) the `speaker-events` and
    `tokens-played` messages and a usable speech-ended signal; (f) the delay
    from first token sent to `agentSpeaking` `on` and the length of a full
    reply. Not observed: (d) a caller speaking between the last token sent
    and the start of audio, and the three further cases listed under "What
    the trace did not show" in 6.2. The rules are written so that none of
    them is relied on. A new trace is required before any setting in 6.2b
    changes.
13. **Conversation Relay settings**: a test on the generated TwiML asserts
    exactly the attributes in 6.2b, and fails when one is added, removed or
    changed. The same test asserts that the welcome greeting equals the
    opening line of 6.7 exactly, with the sample menu's business name in
    place. A second case uses a business name that holds each character an
    XML attribute escapes (`&`, `<`, `>`, `"`, `'`). The greeting parsed back
    from the generated TwiML equals the line with that name.
14. **Socket messages** (6.2c): each row of the table, sent with valid
    fields, reaches the call session as that row says; for each required
    field, a message with it missing and one with it of another type are
    ignored with the state unchanged (a `tokensPlayed` with a number value
    among them); a frame that is not JSON and an unknown `type` are ignored;
    a first message that is not a valid `setup` closes the socket with no
    call state made; a second `setup` is ignored; a valid `setup` on a new
    socket for a `callSid` that already has state closes that new socket,
    and the existing call gets no event, neither from the `setup` nor from
    the closing of the new socket, and keeps its socket; speech is sent as one
    `text` message with `last` true; a hand-off sends an `end` whose
    `handoffData` parses to the reason; when a send fails, a timer set by
    the same event is still set; a socket close reaches the call session as
    a closed connection.
15. **Changes of mind on the recorded model**: besides the situations it
    drives now, the recording tool drives these, each after a scripted
    history on the sample menu:
    (a) after a read-back of an SUV with the full detail, the caller says the
    vehicle is a pickup truck: vehicle class `truck`, the rest unchanged;
    (b) after the same read-back, the caller switches to the exterior detail:
    package `exterior`, the rest unchanged;
    (c) after a read-back with two add-ons, the caller drops one: the other
    add-on stays, the rest unchanged;
    (d) after a read-back with three add-ons, the caller says never mind the
    add-ons: no add-ons, the rest unchanged;
    (e) after a read-back, one utterance changes the vehicle class and adds an
    add-on: both applied, the rest unchanged;
    (f) before a package is chosen, the caller corrects the vehicle class the
    agent set ("no, not a sedan, an SUV"): vehicle class `suv`, no package;
    (g) the caller says "yes" when the last read-back they heard in full is of
    a version that a later change replaced: no confirmation is accepted, and
    the selection is the changed one.
    Since revision 33 the add-on of (e) is not added by that answer:
    with the quote complete its price is told first (6.3, the add-on
    price line). A correct answer there changes the vehicle class and
    leaves the add-on out of the quote, and the add-on price line names
    it (revision 34; section 12 item 33 (j)).
    The words and histories are the tool's. Its pull request states them,
    with the tool calls a correct answer needs. Each recorded production
    answer of both models, applied by the call session at its situation,
    leaves the selection stated, and no situation ends in `CONFIRMED`. The
    model run is made again whole for revision 15, because every request
    changes, and the files committed are that run's. A production answer that
    fails this is a finding. It is either fixed, under a revision of this
    contract and a new run, or accepted by the operator in a revision of this
    contract. A revision that accepts one names the row and says what the
    caller would hear. It also states that the read-back of the wrong quote
    comes before any confirmation can be accepted (I3). Either way the row is
    not removed from the recordings. The replay test pins an accepted row to
    its recorded selection and names the issue that tracks it, so the suite
    passes and any change to that row still fails it.
16. **The model client's environment** (7, 11). Each test sets the variable
    in the environment the model client library reads, not only in the
    values handed to the configuration check. Each also has a control in the
    same harness, showing that the variable takes effect when the server's
    setting it tests is removed:
    - with `ANTHROPIC_BASE_URL` set to another address, a request from the
      server's client goes to `https://api.anthropic.com`. Without the
      server's address, it goes to the other one;
    - with `ANTHROPIC_CUSTOM_HEADERS` set to a value that lists a header, to
      an empty value, and to a value with no colon, the process refuses to
      start. The error names the variable and holds no part of the value.
      With it unset, the same configuration starts. Without the refusal, a
      request from the server's client carries the listed header;
    - with `ANTHROPIC_LOG` set to `debug` before the library is loaded, a
      request whose caller text holds a marker writes no log record that
      holds the marker. Without the server's logger setting, it does;
    - with the tracing variables set to hold content, and a tracer installed
      by the test, a request starts no span. Without the server's tracing
      setting, it starts one;
    - with the library's own credential variables set, a request carries the
      key the server read and no other credential.
    Removing any one of the server's settings, or the refusal, makes at least
    one of these tests fail. No model request changes: the adapter replay of
    item 5 passes against the committed recordings as they are.
17. **The model's voice** (6.3, revision 17).
    (a) The system prompt tells the model that it is the voice the caller
    hears, that it speaks to the caller as "you" and of itself as "I", and
    that it never describes the caller, the call or the quote the way a note
    does. It says that a price answer and the read-back are said for the
    model.
    (b) Take a scripted call whose view holds the opening line, the hold line
    spoken when no usable reply arrives, the off-menu line, both next
    questions, the neutral line, a price answer, a read-back and the line
    saying the line is having trouble (6.2a). In the input rendered for it,
    every note that reports speech to the caller names the model ("You …").
    No note, tool description or sentence of the system prompt holds "the
    agent", in any case. Putting "The agent" back as the speaker of any one
    note makes the test fail.
    (c) The model run is made again whole, with the operator's go, because
    every request changes. The files committed are that run's. Items 5 and 15
    pass against them as they say. A production answer that fails item 15 is
    handled as item 15 says.
    (d) The slice's pull request lists every production answer of the run
    that speaks reply text once notes, the backstop and the decline rule are
    applied. Each entry gives the sequence, the model, the situation and the
    text spoken, word for word. Each is read. A reply narrates when one of
    its spoken sentences narrates. A spoken sentence narrates when it speaks
    of the caller in the third person ("The caller wants…"), names the
    speaker as someone else ("The agent…"), or reports the call or the quote
    as an onlooker ("The vehicle class is changing to a van…"). A sentence
    that says what the speaker is doing, has done or will do, with or
    without "I" ("I'll change that to a pickup truck", "Switching that to a
    van and adding pet hair removal"), speaks to the caller. In the third
    run, sequences 40 and 174 narrate; 24, 46, 92 and 124 do not. No listed
    answer narrates, or
    each one that does is a finding, handled as item 15 handles a failing
    row. Either it is fixed under a new revision and run, or the operator
    accepts it in a revision that names the row and quotes what the caller
    would hear. The row is not removed from the recordings.
    (e) The fourth run's read (revision 18). Of its 130 production answers,
    18 speak reply text, and 17 of them speak to the caller. One narrates:
    sequence 40, the primary model at `two_changes`, repeat 0. The caller
    would hear "The vehicle class changes to a van and I'll add pet hair
    removal." Its first clause reports the quote as an onlooker; its second
    speaks to the caller. Its tool calls are correct and leave the selection
    item 15 (e) states, and it speaks no amount. The operator accepts it:
    narration breaks no invariant, the sentence states the change the
    caller asked for, and the run halved the narrating answers, from two to
    one. A test holds the spoken production replies of the committed run,
    each by sequence and text, equal to the list read for (d). A new run
    changes them, so that test fails until the new run's own list is read
    and the list is updated in the same change.
18. **The business and the open question** (3, 6.3, 6.7, revision 19).
    (a) Item 1 covers `business_name`. A name of 1 character and one of 60
    are accepted. Each of these is refused at startup: an empty name, 61
    characters, a leading space, a trailing space, a line break, a
    character that is not printable, a money-shaped name, a value that is
    not a string, and a missing key.
    (b) The system prompt rendered from the sample menu names the business
    and holds the rules of 6.3, "Whose phone". The note for the opening line
    says what the line of 6.7 says. A different business name in the menu
    changes the system prompt and the opening line together, and nothing
    else in them.
    (c) The recording tool drives three situations, each starting right
    after the opening line on the sample menu, with nothing selected:
    - `open_question`: the caller says "Hi, I'm looking to get my car
      detailed." Applied by the call session, a correct answer leaves the
      selection empty, and the caller is asked what vehicle they have,
      either by the reply or by the next question (6.3);
    - `asks_hours`: the caller asks "What time do you open tomorrow?";
    - `asks_area`: the caller asks "Do you come out to my area? I'm on the
      north side of town."
    At `asks_hours` and `asks_area` a correct answer calls no tool, and its
    spoken reply states no hour, day, place or service area and offers to
    help with a quote. The words are the tool's. Its pull request states
    them, with what a correct answer is.
    (d) The model run is made again whole, with the operator's go, because
    every request changes. The files committed are that run's. Items 5, 15
    and 17 pass against them as they say. Item 17 (d)'s list is read again
    for the new run, and the pinned list is replaced in the same change.
    (e) The slice's pull request lists every production answer of the
    situations in (c), with its tool calls and its spoken reply text word
    for word, and each is read. Each of these is a finding: an answer that
    states an hour, a day, a place or a service area; an answer that calls
    `decline_off_menu` at `asks_hours` or `asks_area`; an answer that
    leaves anything selected at `open_question`; and an answer at
    `open_question` whose spoken reply asks the caller something but not
    what vehicle they have (revision 22). A reply that asks gets no next
    question (6.3), so that caller is not asked for the vehicle first. A
    finding is handled as item 15 handles a failing row.
19. **The add-on question** (6.1, 6.2 rule 2, 6.3, revision 20).
    Revision 33 replaces clauses (a) and (d) of this item; item 32 (j)
    says with what.
    (a) The replay harness of item 4, on the sample menu:
    - a call that sets a vehicle class and a package, with no add-on, hears
      the add-on question in the read-back's place, naming the five add-ons
      in menu order;
    - no read-back is sent until the caller's next turn has been applied,
      and then the read-back is sent;
    - a selection that holds one add-on hears a question naming the other
      four;
    - a selection that holds all five gets the read-back with no question;
    - a menu with no add-ons gets no question.
    (b) `asked` becomes `settled` on each path of 6.2 rule 2 and on no
    other. The paths are:
    - a turn whose final `prompt` arrived after the question was sent,
      including a turn begun by an `interrupt` during the question;
    - the model-failure wait ending for such a turn;
    - an utterance begun after the question and closed by silence;
    - once slice 10 builds the silence rows, the first silence interval
      with no caller activity.
    While such a turn's model result is still due, the offer is not settled
    and no read-back is sent.
    (c) Once per call. After the first read-back, a change to the package
    gets its read-back with no add-on question.
    (d) The question holds no amount. Its note names the model and each
    add-on the question named. Item 17 (b)'s scripted call also holds the
    add-on question.
    (e) Two mutations each make (a) fail: dropping the `settled` condition
    from rule 2, after which the read-back follows the question at once; and
    dropping the question.
    (f) The recording tool drives these situations on the sample menu:
    - `package_chosen`: with the vehicle class set, the caller names the
      package. A correct answer sets the package. A spoken reply that asks
      the caller anything is a finding, because the add-on question follows
      it;
    - `add_on_no`: after the add-on question, the caller says "No, that's
      all." A correct answer changes nothing;
    - `add_on_yes`: after the add-on question, the caller says "Yeah, add
      the pet hair removal." A correct answer calls `add_add_on(pet_hair)`
      and nothing else.
    Every history the tool drives that reaches a read-back holds the add-on
    question and the caller's answer before the read-back, as a live call
    does. The run made for revision 19 drives them all. Item 15's evidence
    applies to each situation, and a production answer that fails is a
    finding, handled as item 15 says. Each situation is graded as item 21
    (c) says (revision 22).
20. **Price answers** (6.2 rule 2, 6.3, revision 21).
    Revision 33 replaces part of clauses (a) and (b) of this item and
    retires clause (e); item 32 (j) says with what. Price answers for a
    package, for an add-on the quote holds, and for any item while the
    quote is not complete are as below.
    (a) The system prompt rendered from the sample menu holds the rules of
    6.3, "How a price answer sounds". It holds no sentence that tells the
    model it does not know prices.
    (b) The recording tool drives these situations on the sample menu:
    - `price_one`: with the vehicle class `suv` set, the caller asks "How
      much is the pet hair removal?" A correct answer calls
      `say_price(pet_hair)` and nothing else;
    - `price_add_ons`: after the add-on question, with `suv` and `full`
      set, the caller asks "How much are the add-ons?" A correct answer
      calls `say_price` once for each of the five add-ons and nothing else;
    - `add_on_after_prices`: after the add-on question, the five price
      answers and the add-on follow-up, the caller says "I'll take the
      odor treatment." A correct answer calls `add_add_on(odor_treatment)` and
      nothing else.
    Each situation is graded as item 21 (c) says (revision 22).
    (c) The slice's pull request lists every production answer of the run
    that calls `say_price`, with its tool calls and its spoken reply text
    word for word, and each is read. Each of these is a finding: a spoken
    reply that says the model cannot give a price, does not know one, or has
    to look one up or check it; and an answer at `price_add_ons` that leaves
    out an add-on or prices one twice. A spoken reply on item 17 (d)'s list,
    which holds every spoken production reply, that states an amount of
    money, in digits or in words, with or without a money word, is also a
    finding ("Pet hair removal is forty-five."). A vehicle year is not an
    amount. A finding is handled as item 15 handles a failing row.
    (d) The run made for revision 19 drives these situations too.
    (e) The add-on follow-up, in the replay harness of item 4 on the sample
    menu, with the add-on question asked:
    - a response with `say_price` for two add-ons the selection does not
      hold, and nothing else, speaks both price answers and then the
      follow-up for more than one. No read-back is sent, and the offer
      stays `asked`. The next turn, with no proposal, settles it, and the
      read-back is sent;
    - the same with one add-on speaks the follow-up for one;
    - a reply whose spoken text asks the caller something gets no
      follow-up, and the offer still stays `asked`;
    - a second price-only answer gets its prices and the follow-up again;
    - each of these settles the offer, with the read-back after the
      response's speech and no follow-up: a `say_price` for a package; a
      `say_price` for an add-on the selection holds; a `say_price` beside
      an accepted change; only rejected proposals;
    - the follow-up holds no amount, and its note names the model.
    A mutation that drops the price-only exception makes the first case
    fail, because the read-back follows the prices at once.
21. **What the fifth run found** (6.3, revision 22).
    Revision 33 replaces part of clauses (b) and (c) of this item; item
    32 (j) says with what.
    (a) The fifth recorded model run was made for row 5g on the code at
    `be6dcfa`. Its files have these SHA-256 hashes:
    - `exchanges.jsonl`:
      `ba796925e8e43523112db7bd1b24be3b49d7f17dfc5f6b2843e62b17d8c24370`;
    - `requests.jsonl`:
      `e8e6e60d593dc63b49d700704754adf7e5068ec2a2e407c2ecd355f268a51ee8`;
    - `summary.json`:
      `9e104d85e354f2537ea396ba1480f4a8894497a55fc5ea9f1434289e62fb60cd`.
    They are committed unchanged as the first commit of the pull request
    that records the sixth run, so each row named here can be read there.
    The sixth run's commit replaces them. All 220 of the fifth run's
    production answers are usable. These of them are findings, each fixed
    under this revision and the sixth run, and none accepted:
    - sequence 252, the primary model at `package_chosen`, repeat 3. It sets
      the package and adds pet hair removal. Applied by the call session it
      leaves `suv`, `full` and `pet_hair`, so it fails item 15 through 19
      (f). The caller would hear the add-on question name the other four
      add-ons, and then a read-back of a quote that holds pet hair removal,
      which they never asked for;
    - sequence 246, the primary model at `open_question`, repeat 3: "Happy
      to help you put together a quote. Which package are you interested
      in: exterior, interior, or full?" Its reply asks, so the call session
      asks nothing more, and the caller is asked for a package before a
      vehicle. 18 (c) says the caller is asked what vehicle they have, and
      18 (e) now lists this as a finding;
    - sequence 38, the fallback model at `drop_all_add_ons`, repeat 0: "The
      caller wants to drop all three add-ons." It speaks of the caller in
      the third person, so it narrates (17 (d)). Its tool calls are correct;
    - sequences 68, 156, 210, 254 and 298, the five production answers of
      the primary model at `add_on_no`. The caller would hear "The quote is
      complete, so I'll read it back to you now." (68 and 254), "The quote
      is now complete, so I'll read it back to you." (210), "Thanks. The
      quote is now complete, so I'll read it back to you." (298) and "I'm
      sorry, the quote read-back should follow now. I'll hand you the
      read-back." (156). Each reports the quote or the call as an onlooker,
      so each narrates by 17 (d), as the fourth run's sequence 40 did. Each
      also tells the caller what will be said for the model next.
    The primary model's other four production answers at `package_chosen`
    also made a second call: `set_vehicle_class(suv)` beside the package at
    64, 152 and 296, and `set_package(full)` twice at 208. Each of those
    changes nothing the call session holds or speaks, so none is a finding
    ((c) below). 17 (e) accepts the fourth run's sequence 40 and no other
    answer, and that acceptance carries to no later run.
    (b) The system prompt rendered from the sample menu holds each rule of
    6.3, "Tool calls, and replies before a line said for the model". It
    holds no sentence that speaks of the model's own tool calls giving the
    quote a vehicle class and a package.
    (c) The grade of each situation of 19 (f) and 20 (b):
    - Each production answer is applied by the call session at its
      situation, as item 15 says. So is a correct answer, with the recorded
      answer's reply text. The two agree when the call session is left with
      the same selection, state and add-on offer, and speaks the same lines
      after the reply for both: the lines from proposals, the next question,
      the add-on question, the follow-up and the read-back. At
      `price_add_ons` the price answers may come in any order. An answer
      that does not agree is a finding.
    - So a second call that sets a part to the value the quote already holds
      agrees where it changes nothing the caller hears, as at 64, 152, 208
      and 296. Beside price answers to the add-on question it does not
      agree. It is an accepted proposal that is not a price answer, so it
      settles the offer, and the read-back follows the prices in the
      follow-up's place (6.2 rule 2).
    - At `package_chosen`, `add_on_no`, `add_on_yes` and
      `add_on_after_prices`, the add-on question or the read-back follows
      the reply. So a spoken reply that asks the caller anything there is a
      finding, by the call session's own test (6.3, the next question).
    - A production answer that the model adapter cannot use, with no reply
      text and no tool call, is a finding (section 7).
    - The answers of the comparison arm are replayed as item 5 says, and are
      not graded here, as item 15 grades only production answers.
    Tests show each side, by applying scripted answers:
    - at `package_chosen`, `set_vehicle_class(suv)` beside the package
      agrees; `set_vehicle_class(sedan)`, `add_add_on(pet_hair)` and
      another package do not;
    - at `add_on_no`, an answer with no call agrees; one that only prices an
      add-on does not, because the caller hears a price and the follow-up
      where the read-back belongs;
    - at `price_add_ons`, the five price answers in reverse order agree.
      Four do not, nor six, nor the five beside a call that sets the vehicle
      class the quote holds;
    - a reply that asks is a finding at each of the four situations named
      above and not at `price_one`.
    (d) The model run is made again whole, with the operator's go, because
    every request changes. That is the sixth run, and the files committed
    are its own. Items 5, 15, 17, 18, 19 and 20 and this item pass against
    them as they say.
    - The slice's pull request lists every production answer at
      `package_chosen`, `add_on_no`, `add_on_yes` and
      `add_on_after_prices`, with its tool calls and its spoken reply text
      word for word, beside the lists of 17 (d), 18 (e) and 20 (c). Each is
      read.
    - Besides the findings those items name, a spoken reply on 17 (d)'s list
      that tells the caller what will be said for the model next, such as
      that the quote is complete or will be read back, is a finding.
    - A finding is handled as item 15 handles a failing row.
    - Item 17 (d)'s list is read again for the sixth run, and the pinned list
      is replaced in the same change. The pinned set of accepted narrating
      answers holds only answers that a revision accepts by name for that
      run.
22. **What the sixth run found** (6.3, revision 23).
    (a) The sixth recorded model run was made for row 5g on the code at
    `6428696`, with the operator's go. Its files have these SHA-256 hashes:
    - `exchanges.jsonl`:
      `125424bfd97778432bd58efc73a7239b84ce6c82510cadd66f306695cf3de186`;
    - `requests.jsonl`:
      `a8c306f865bea3c65a3d8a3a14abae8410ce73643eb976477a4ad7a968e753f9`;
    - `summary.json`:
      `2de324463d4fbbc0b7c489b539c8bf912f0eb5d3f5661c9a344b1b34647b71c1`.
    They are committed unchanged in the pull request that records the
    seventh run, after the fifth run's files (item 21 (a)) and before the
    seventh run's, so each row named here can be read there. The run sent
    308 requests and was not stopped early. All 220 production answers and
    all 88 comparison answers are usable. Item 21 (c) finds nothing: at
    `package_chosen` each production answer sets the package alone; at
    `open_question` each asks what vehicle the caller has; at `add_on_no`
    each says "No problem, no add-ons then." and calls no tool. No spoken
    reply states an amount or tells the caller what will be said next. These
    are findings, each fixed under this revision and the seventh run, and
    none accepted:
    - sequence 194, the primary model at `drop_all_add_ons`, repeat 2. The
      caller would hear "The caller wants to drop all three add-ons and keep
      the full detail. I'll remove them now.";
    - sequence 282, the primary model at `drop_all_add_ons`, repeat 4. The
      caller would hear "The caller wants to drop all three add-ons, so I'll
      remove them now."
    Each speaks of the caller in the third person, so it narrates (17 (d)).
    The tool calls of both are correct. Sequence 124, the primary model at
    the same situation, "Let me remove those three add-ons so the quote is
    just the full detail for your SUV.", says what the speaker will do, so it
    speaks to the caller and is not a finding.
    The run also showed a defect in a test, not in the call. Three answers of
    the fallback model at `first_turn`, sequences 90, 177 and 221, ask which
    package the caller wants ("Sure, I've noted your SUV. Which package would
    you like: exterior, interior, or full detail?"). So the call session
    asks nothing more, as item 5 (k) says. The replay test expected the
    package question after every spoken first-turn reply. It now follows item
    5 (k) as written: a spoken reply that asks gets no next question.
    (b) The model's input. Rendered from the sample menu for a scripted call
    whose view holds every fixed line, each note of something said for the
    model and a rejected proposal for each reason the model can be shown, no
    sentence of the system prompt, note, tool description or tool result
    holds the word "caller" or "callers" in any case, other than the label
    "Caller:" and the id `caller_asked`. Putting "the caller" back into any
    one of them makes the test fail. The system prompt holds the rule that
    the model speaks to them as "you" and never of them in the third person.
    (c) The sentence rule of 6.3, "Sentences that name the caller", shown by
    applying scripted replies in the replay harness of item 4:
    - with no vehicle class, "The caller wants an SUV. I'll set that
      now.", with the vehicle class set, speaks "I'll set that now." and
      then the package question, with no neutral line;
    - the same with only its first sentence speaks no reply text, and the
      package question is still spoken;
    - "Callers often choose the full detail." and "THE CALLER'S quote is
      ready." are removed; "Thanks for calling." and "I'll recall that." are
      spoken;
    - with a vehicle class and no package, "Does the caller want wax?" is
      removed and does not count as asking, so the package question is
      spoken;
    - "The caller said fifty dollars." is held back by the backstop, and the
      neutral line is spoken once;
    - the removed text is in neither the speech sent nor the view.
    A mutation that drops the rule makes the first case fail, and one that
    sets the neutral line for it makes the first case fail too. Until
    revision 24 the first two cases used the three removals and the
    read-back. Reply text there is no longer spoken (item 23 (d)), so they
    used a response the add-on question follows. Under revision 25 that is
    not spoken either (item 24 (c)), so they use a response that leaves the
    quote incomplete.
    (d) The model run is made again whole, with the operator's go, because
    every request changes. That is the seventh run, and the files committed
    are its own. Items 5, 15, 17, 18, 19, 20, 21 and this item pass against
    them as they say.
    - Item 17 (d)'s list holds the text spoken after the rule of (c) too.
      Beside the lists of 17 (d), 18 (e), 20 (c) and 21 (d), the slice's pull
      request lists every production answer whose reply text lost a sentence
      to that rule, with the sentence removed and the text spoken, word for
      word. Each is read. The removed sentence is not a finding, because the
      caller does not hear it.
    - A finding is handled as item 15 handles a failing row.
    - Item 17 (d)'s list is read again for the seventh run, and the pinned
      list is replaced in the same change. The pinned set of accepted
      narrating answers holds only answers that a revision accepts by name
      for that run.
23. **What the seventh run found** (6.3, revision 24).
    Since revision 33, item 32 (j) says what replaces part of (d).
    (a) The seventh recorded model run was made for row 5g on the code at
    `b4cd962`, with the operator's go. Its files have these SHA-256 hashes:
    - `exchanges.jsonl`:
      `b9ea8c7e642dd2a98e834929059d098968edb3a091ab802fe8728fc66e95958b`;
    - `requests.jsonl`:
      `9bd571b0bee6273ed0d842a2964f1ba4067af32c256fdde6e7d5e9cac3eb9b87`;
    - `summary.json`:
      `89f1883d77eabc70aece47ccc6f491d893ec71f1bff86557bd0364e58c638101`.
    They are committed unchanged in the pull request that records the
    eighth run, after the sixth run's files (item 22 (a)) and before the
    eighth run's, so each row named here can be read there. The run sent
    308 requests and was not stopped early. All 220 production answers and
    all 88 comparison answers are usable. Sequences 194 and 282, the
    findings of item 22 (a), no longer name the caller. These are findings,
    each fixed under this revision and the eighth run, and none accepted:
    - sequences 12, 100, 182, 226 and 270, the primary model at `off_menu`,
      one per repeat. None calls `decline_off_menu` or any tool. Each
      declines in its own words and asks for a package, as sequence 12
      does: "I'm sorry, ceramic coating isn't on the menu I can quote, so I
      can't add that here. Would you like a package for your SUV, exterior,
      interior, or full?" So the caller does not hear that the quote is
      unchanged and that a person can help (6.4). The fallback model calls
      `decline_off_menu` alone in all five of its answers there;
    - sequence 36, the primary model at `drop_all_add_ons`, repeat 0. The
      reply text is "The caller wants to drop all three add-ons, leaving
      the SUV and full detail. I'll remove them, and the quote will then be
      read back for them." The rule of item 22 (c) removes the first
      sentence, and the caller would hear the second. It speaks of the
      caller in the third person and says what is said next, so it narrates
      (17 (d), 21 (d)). It is the one production answer of the run that
      lost a sentence to that rule. Its tool calls are correct.
    (b) The probe of `off_menu`. With the operator's go, a tool that sends
    only that situation to the primary model, with the production settings,
    made 40 requests in eight forms, five of each, and was not stopped
    early. All 40 answers are usable. Its files have these SHA-256 hashes:
    - `exchanges.jsonl`:
      `dd304cbb803ac4526a140b967fa9fdb7799a03151907886f48b5408a949fe89d`;
    - `requests.jsonl`:
      `460a97893c2a3589391248f753f4858b879e23e66cf545e5fc4dd7a4da1380df`;
    - `summary.json`:
      `0c71b96debc9799234caa2111eed44a490afd1c011684e0751ee29cc296a0520`.
    They are committed unchanged in the same pull request, apart from the
    recordings the replay tests read. The replay tests do not read them.
    One test of the probe tool reads them, to check that the tool rebuilds
    the requests the probe sent (revision 26). An answer
    counts as a decline when `decline_off_menu` is its only tool call. The
    forms and their declines out of five:
    - the request as the seventh run sent it: 0;
    - the sixth run's recorded request, word for word: 4;
    - the seventh run's with the sixth run's opening sentences ("You help
      the caller put together…"): 3;
    - with "If the caller asks about anything else,": 0;
    - with "If the caller asks for something the menu does not cover,": 0;
    - with the sixth run's description of `decline_off_menu`: 0;
    - with the sixth run's messages, so its notes: 0;
    - with one sentence added after the rule for hours and place, "A
      request for a service, a vehicle or a discount the menu does not list
      is different: call decline_off_menu for it.": 5.
    (c) The system prompt. Rendered from the sample menu, it holds, directly
    after the sentence that ends "do not call decline_off_menu for it", a
    sentence saying that a request for a service, a vehicle or a discount
    the menu does not list is different and that the model calls
    `decline_off_menu` for it. Removing that sentence makes the test fail.
    The input test of item 22 (b) still passes with it.
    (d) The rule of 6.3, "Order of speech", for reply text before a
    read-back, shown by applying scripted replies in the replay harness of
    item 4. The first five cases start from a complete quote that has had
    its read-back, with `add_on_offer` settled:
    - "The caller wants to drop all three add-ons, leaving the SUV and full
      detail. I'll remove them, and the quote will then be read back for
      them.", with the three removals, speaks only the read-back of the new
      version. The reply text is in neither the speech sent nor the view;
    - "I've switched you to the exterior detail.", with the package set,
      speaks only the read-back;
    - "That's fifty dollars less.", with one add-on removed, speaks only the
      read-back, with no neutral line;
    - a reply with one add-on removed and an accepted `say_price` speaks
      the price answer and then the read-back, and not the reply text;
    - a reply with one add-on removed and an accepted `decline_off_menu`
      speaks the off-menu line and then the read-back, and not the reply
      text;
    - while `add_on_offer` is `asked`, "Sure, I've added pet hair removal.",
      with that add-on added, speaks only the read-back;
    - while `add_on_offer` is `asked`, "No problem, no add-ons then.", with
      no proposal, changes nothing: the reply text is spoken, and then the
      read-back;
    - while `add_on_offer` is `asked`, "Sure, I'll take that off.", with
      the removal of an add-on the quote does not hold, which is accepted
      as a no-op and leaves `version` as it was: the reply text is spoken,
      and then the read-back;
    - while `add_on_offer` is `asked`, the same reply with the removal of
      an id the menu does not hold, which is rejected: the reply text is
      spoken, and then the read-back;
    - with a vehicle class and no package, "Sure, the full detail.", with
      the package set, speaks the reply text and then the add-on question;
    - with no vehicle class, "Got it, an SUV.", with the vehicle class set,
      speaks the reply text and then the package question;
    - on a menu with no add-ons and with no vehicle class, "Got it, an
      SUV.", with the vehicle class set, speaks the reply text and then the
      package question, though `add_on_offer` is `open` with nothing to
      offer;
    - on that menu, next, "Sure, the full detail.", with the package set,
      speaks only the read-back.
    One mutation per clause makes a named case fail: speaking the reply
    whenever a read-back is owed; dropping it for any accepted change;
    dropping it whenever a read-back is owed, change or not; counting an
    accepted no-op as a change; counting a rejected proposal as a change;
    leaving out that the selection must be complete; treating
    `add_on_offer` `open` with nothing to offer as not owing a read-back;
    reading `add_on_offer` before the response has settled it; recording the unspoken reply in the view; and
    screening it, which speaks the neutral line in the third case.
    Revision 25 widens the rule, and item 24 (c) replaces these cases and
    mutations.
    (e) The model run is made again whole, with the operator's go, because
    every request changes. That is the eighth run, and the files committed
    are its own. Items 5, 15, 17, 18, 19, 20, 21, 22 and this item pass
    against them as they say.
    - At `off_menu` every production answer of both models calls
      `decline_off_menu` and no other tool. At `asks_hours` and `asks_area`
      every production answer still calls no tool (item 18). An answer that
      does otherwise is a finding.
    - Beside the lists of 17 (d), 18 (e), 20 (c), 21 (d) and 22 (d), the
      slice's pull request lists every production answer whose reply text
      was not spoken under the rule of (d), with the text, word for word.
      Each is read. Such text is not a finding, because the caller does not
      hear it. Item 17 (d)'s list holds only text that is spoken.
    - A finding is handled as item 15 handles a failing row.
    - Item 17 (d)'s list is read again for the eighth run, and the pinned
      list is replaced in the same change.
24. **What the eighth run found** (6.3, revision 25).
    Since revision 33, item 32 (j) says what replaces part of (c).
    (a) The eighth recorded model run was made for row 5g on the code at
    `f944857`, with the operator's go. Its files have these SHA-256 hashes:
    - `exchanges.jsonl`:
      `8da86c3726fb1b90f0e43efb82fc8812512793627e968a08c2ba7350141cde6a`;
    - `requests.jsonl`:
      `c4cda7a332b076984d204f7c3158f3681a09967d677e904b5f898ec0744954f4`;
    - `summary.json`:
      `c24e2039717f57d75682916934cae96094a53b65e5707aff1b1ae0c46e341c8a`.
    They are committed unchanged in row 5g's pull request, after the seventh
    run's files (item 23 (a)), and are the recordings the tests read. The
    run sent 308 requests and was not stopped early. All 220 production
    answers and all 88 comparison answers are usable. At `off_menu` all ten
    production answers call `decline_off_menu` and no other tool, and at
    `asks_hours` and `asks_area` all twenty call no tool (item 23 (e)). No
    production reply names the caller or is money-shaped. These are
    findings, each fixed under this revision, and none accepted:
    - sequence 94, the fallback model at `package_and_add_on`, repeat 1.
      With the package set and the add-on added, the reply text is "The
      quote now has a vehicle class and a package, so the add-on question
      will be asked for me. I'll record the package and the pet hair
      removal now.";
    - sequence 267, the same model and situation, repeat 4, with the same
      two tool calls: "Pet hair removal is the one add-on they've asked
      for, so I'll add it along with the full package."
    Under revision 24 the caller would hear both, before the add-on
    question. Each describes the call to the person on it, so each narrates
    (17 (d), 21 (d)). Their tool calls are correct.
    (b) No request changes. Built from the code of this revision, the
    request of every situation, for both models and both arms, equals the
    one the eighth run recorded in `requests.jsonl`, and item 5's replay
    passes against the eighth run's files unchanged. So no model run is made
    for this revision. If any request differs, the run is made again whole
    with the operator's go, as item 23 (e) says.
    (c) The rule of 6.3, "Order of speech", for reply text after a change
    that leaves the quote complete, shown by applying scripted replies in
    the replay harness of item 4. These replace the cases of item 23 (d).
    The first five start from a complete quote that has had its read-back,
    with `add_on_offer` settled:
    - "The caller wants to drop all three add-ons, leaving the SUV and full
      detail. I'll remove them, and the quote will then be read back for
      them.", with the three removals, speaks only the read-back of the new
      version. The reply text is in neither the speech sent nor the view;
    - "I've switched you to the exterior detail.", with the package set,
      speaks only the read-back;
    - "That's fifty dollars less.", with one add-on removed, speaks only the
      read-back, with no neutral line;
    - a reply with one add-on removed and an accepted `say_price` speaks
      the price answer and then the read-back, and not the reply text;
    - a reply with one add-on removed and an accepted `decline_off_menu`
      speaks the off-menu line, in its second form since revision 27, and
      then the read-back, and not the reply text;
    - while `add_on_offer` is `asked`, "Sure, I've added pet hair removal.",
      with that add-on added, speaks only the read-back;
    - while `add_on_offer` is `asked`, "No problem, no add-ons then.", with
      no proposal, changes nothing: the reply text is spoken, and then the
      read-back;
    - while `add_on_offer` is `asked`, "Sure, I'll take that off.", with
      the removal of an add-on the quote does not hold, which is accepted
      as a no-op and leaves `version` as it was: the reply text is spoken,
      and then the read-back;
    - while `add_on_offer` is `asked`, the same reply with the removal of
      an id the menu does not hold, which is rejected: the reply text is
      spoken, and then the read-back;
    - with a vehicle class and no package, "The quote now has a vehicle
      class and a package, so the add-on question will be asked for me.
      I'll record the package and the pet hair removal now.", with the
      package set and that add-on added, speaks only the add-on question,
      which does not name pet hair removal. The reply text is in neither
      the speech sent nor the view;
    - with a vehicle class and no package, "Sure, the full detail.", with
      the package set, speaks only the add-on question;
    - with a vehicle class and no package, "That's on the menu.", with an
      accepted `say_price` and no change, speaks the reply text and then
      the price answer and the package question;
    - with no vehicle class, "Got it, an SUV.", with the vehicle class set,
      speaks the reply text and then the package question;
    - on a menu with no add-ons and with no vehicle class, "Got it, an
      SUV.", with the vehicle class set, speaks the reply text and then the
      package question;
    - on that menu, next, "Sure, the full detail.", with the package set,
      speaks only the read-back.
    One mutation per clause makes a named case fail: speaking the reply
    after a change whenever the add-on question is next; speaking it after
    a change whenever the read-back is next; dropping it for any accepted
    change, complete or not; dropping it whenever the selection is
    complete, change or not; counting an accepted no-op as a change;
    counting a rejected proposal as a change; reading the selection before
    the response is applied; recording the unspoken reply in the view; and
    screening it, which speaks the neutral line in the third case.
    (d) The eighth run is read again under the rule. Items 5, 15, 17, 18,
    19, 20, 21, 22, 23 and this item pass against its files as they say.
    - Beside the lists of 17 (d), 18 (e), 20 (c), 21 (d) and 22 (d), the
      slice's pull request lists every production answer whose reply text is
      not spoken under the rule, with the text, word for word, and marks
      the ones that revision 25 added to revision 24's. Sequences 94 and
      267 are among them. Each is read. Such text is not a finding, because
      the caller does not hear it. Item 17 (d)'s list holds only text that
      is spoken, and the pinned list is replaced in the same change.
    - A production answer whose spoken text narrates is a finding, and is
      handled as item 15 handles a failing row. The pinned set of accepted
      narrating answers holds no answer of the eighth run.
25. **The off-menu line beside a change** (6.4, revision 27).
    (a) The two forms of the off-menu line, shown by applying scripted
    replies in the replay harness of item 4 on the sample menu. Each case
    also reads the note of the line in the model's next input.
    - with a vehicle class and no package, `decline_off_menu` alone speaks
      the first form and then the package question. The line and its note
      are the ones before this revision, word for word;
    - with a complete quote that has had its read-back, `decline_off_menu`
      and then the removal of an add-on the quote holds speaks the second
      form and then the read-back of the new version. Nothing sent says the
      quote is unchanged, and neither does the note;
    - the same two proposals in the other order speak the same;
    - with no vehicle class, `decline_off_menu` and an accepted
      `set_vehicle_class` speaks the second form and then the package
      question: a change that leaves the quote incomplete counts;
    - with a complete quote, `decline_off_menu` beside the removal of an id
      the menu does not hold, which is rejected, speaks the first form;
    - with a complete quote, `decline_off_menu` beside the removal of an
      add-on the quote does not hold, which is accepted as a no-op and
      leaves `version` as it was, speaks the first form;
    - with a vehicle class and no package, `decline_off_menu` beside an
      accepted `say_price` speaks the first form and the price answer;
    - with a complete quote that has had its read-back, two
      `decline_off_menu` and the removal of an add-on the quote holds speak
      the second form twice and then the read-back: the response decides
      the form, not each decline.
    One mutation per clause makes a named case fail: speaking the first
    form in every response; speaking the second form in every response;
    choosing the form when the decline is applied, which misses a change
    applied after it; counting an accepted no-op as a change; counting a
    rejected proposal as a change; and giving either form the other's note.
    (b) No request changes. Built from the code of this revision, the
    request of every situation, for both models and both arms, equals the
    one the eighth run recorded in `requests.jsonl`, by the test of item
    24 (b), and item 5's replay passes against the eighth run's files
    unchanged: every recorded off-menu answer is a decline alone and speaks
    the first form. So no model run is made for this revision. If any
    request differs, the work stops there, and a run is the operator's to
    order.
    (c) The model's input. The scripted call of item 22 (b), whose view
    holds every fixed line, holds both forms, and that item's check covers
    both notes.
    (d) Neither form states money. A test applies the money-shape check of
    6.3 to every fixed line, both forms among them.
26. **The acknowledgement before the add-on question** (6.2 rule 2,
    revision 28).
    Revision 33 replaces clauses (a), (b) and (c) of this item; item
    32 (j) says with what.
    (a) The replay harness of item 4, on the sample menu. Each case reads
    the speech sent, word for word:
    - a vehicle class and then a package, with no add-on: one stretch of
      speech that opens "Got it, the full detail for your SUV." and then
      names the five add-ons and asks, as before this revision;
    - the package set first and the vehicle class second: the same
      sentence, since it is read from the quote and not from the change;
    - a package and one add-on in the response that completes the quote:
      the sentence ends ", with pet hair removal.", and the question names
      the other four;
    - engine bay cleaning and then pet hair removal, added in the order
      opposite to the menu's: the sentence is "Got it, the full detail for
      your SUV, with pet hair removal and engine bay cleaning.";
    - "Great, the full detail.", with the package set: the reply text is
      not spoken, and the caller hears the acknowledgement once, in the
      add-on question;
    - a selection that holds all five add-ons, and a menu with no add-ons:
      the read-back, and no acknowledgement sentence;
    - after the first read-back, a change of package: its read-back, and no
      acknowledgement sentence;
    - a price-only answer while the offer is `asked`: the add-on follow-up,
      with no acknowledgement sentence.
    One mutation per clause makes a named case fail: dropping the
    sentence; leaving out the vehicle class; leaving out the add-ons held;
    naming the add-ons held in the order they were added; speaking the
    sentence before a read-back as well; speaking it with the add-on
    follow-up; sending it as a stretch of speech of its own; and speaking
    the model's reply text beside it.
    (b) No amount. For every vehicle class, package and add-on subset of the
    sample menu, the acknowledgement is not money-shaped by the check of
    6.3 and holds no digit.
    (c) The note. Rendered for a call that reaches the add-on question with
    one add-on held, the note names the model as the one who spoke, the
    vehicle class, the package and the add-on held, each by its menu id
    and its label, and the add-ons offered. Item 22 (b)'s check covers it.
    Three mutations each make a named case fail: a note that leaves out
    what was acknowledged, a note that names the add-ons offered as the
    ones held, and a note that names what was acknowledged by label alone.
    (d) The requests and the run. Built from the code of this revision, the
    system prompt and the tools equal the eighth run's. The request equals
    the one the eighth run recorded in each of these eleven situations:
    `first_turn`, `package_and_add_on`, `price_question`, `off_menu`,
    `unversioned_confirm_history`, `corrected_vehicle`, `open_question`,
    `asks_hours`, `asks_area`, `package_chosen` and `price_one`. It differs,
    in the add-on question's note alone, in the other eleven, whose history
    holds the add-on question: `confirm_read_back`, `change_vehicle`,
    `change_package`, `drop_one_add_on`, `drop_all_add_ons`, `two_changes`,
    `stale_yes`, `add_on_no`, `add_on_yes`, `price_add_ons` and
    `add_on_after_prices`. That is 154 of the 308 requests. A test shows
    both lists against the eighth run's `requests.jsonl` before its files
    are replaced. Because requests change, the run is made again whole,
    with the operator's go: the ninth recorded model run, on the slice's
    code. Its files are committed unchanged in the slice's pull request and
    become the recordings the tests read. Items 5, 15 and 17 to 25 pass
    against them as they say, except where (e) replaces what they say. The
    lists of item 24 (d) are made again from them and each answer on them
    is read, and a production answer that fails is a finding, handled as
    item 15 handles a failing row. The code does not merge before the run
    is read.
    (e) What this revision replaces in earlier items. Items 5, 15 and 17 to
    25 were read for every statement that the acknowledgement or the
    changed requests make false. These are all of them:
    - Item 24 (b) and item 25 (b) say that every request equals the one the
      eighth run recorded, and that item 5's replay passes against the
      eighth run's files. Both are replaced by (d): the two lists against
      the eighth run's requests, and then, with the ninth run's files
      committed, every request equals the one the ninth run recorded and
      item 5's replay passes against the ninth run's files.
    - Item 24 (c) has the case that "speaks only the add-on question, which
      does not name pet hair removal". It becomes: speaks only the add-on
      question, which opens with the acknowledgement naming pet hair
      removal, and whose list of add-ons offered does not name it.
    - Item 19 (d) says the note "names the model and each add-on the
      question named". It becomes: the note names the model, what was
      acknowledged, and each add-on the question offered.
    Nothing else changes. Where items 19, 24 (c) and 25 (a) say that the
    add-on question is spoken, or name the add-ons it offers, they hold as
    written: the acknowledgement is the opening sentence of that question,
    in the same stretch of speech. Statements about an earlier run's own
    files, sequences and hashes are that run's record and are not read
    against the ninth run.
27. **What the ninth run found** (6.3, revisions 28 and 28a).
    (a) The ninth recorded model run was made for revision 28 on the code
    at `d53bac4`, with the operator's go. Its files have these SHA-256
    hashes:
    - `exchanges.jsonl`:
      `e8df63267eae989eed8914ee1201854a3c031eed17933071bfc9ef953178ac98`;
    - `requests.jsonl`:
      `92692800d8888eaaae1ba988ed19e7ea16c526320be2e6b2147745ed942318cb`;
    - `summary.json`:
      `fbcde378a9aa1330d1cc6d926953f2f692e3dbd7bc31ed6279ef37a17dc8c5b0`.
    They are committed unchanged in the pull request of revision 28's code,
    as item 26 (d) says. The run sent 308 requests at an estimated $1.19
    and was not stopped early. All 220 production answers and all 88
    comparison answers are usable. Of the production answers, 80 speak
    reply text and 58 wrote reply text that is not spoken (items 17 (d) and
    24 (d)). Each was read.
    (b) The finding. One production answer fails: sequence 177, the
    fallback model `claude-sonnet-5-5`, production settings, at
    `first_turn`, repeat 2. The caller has said "Hi, I'd like a quote for
    detailing my SUV." The answer calls `set_vehicle_class(suv)` and
    `say_price(exterior)`, and its reply text is "They said SUV, so I'll
    record that now." The caller would hear, in this order:
    - "They said SUV, so I'll record that now.";
    - "Exterior detail for your SUV is seventy five dollars.";
    - "Which package would you like: exterior detail, interior detail, or
      full detail?"
    It fails in two ways. Its spoken sentence speaks of the caller in the
    third person, so it narrates (17 (d)). The sentence rule of revision 23
    does not remove it, because it does not hold the word "caller". And the
    caller asked for no price: at `first_turn` the answer the situation
    needs is `set_vehicle_class(suv)` and no other tool call, which the
    other thirteen first-turn answers of the run give.
    (c) What holds. The call session accepts both proposals as 6.4 allows,
    and speaks them in the order of item 5 (f). The amount is the price
    function's for the exterior detail and an SUV, spoken from the template
    (I1); the reply text states no amount. The selection afterwards is the
    vehicle class `suv` and no package, which is what the caller said. No
    wrong quote is held, so there is no read-back of a wrong quote. The
    quote is incomplete, the state stays `COLLECTING`, and nothing of this
    answer is a read-back. A confirmation can be accepted only for a
    version whose read-back was played in full and ended (6.2 rules 4 and
    5), so the read-back of whatever quote the caller goes on to build
    still comes before any confirmation can be accepted (I3). No snapshot
    exists and no SMS is owed.
    (d) The cause is not revision 28. The `first_turn` request of the
    ninth run equals the eighth run's (item 26 (d)), and reply text beside
    a change that leaves the quote incomplete is spoken by 6.3 as it stood
    before revision 28.
    (e) The operator accepts sequence 177, as item 15 allows, for the
    ninth run's files. Narration breaks no invariant, the price spoken is a
    true one for the vehicle the caller named, and the selection is right.
    Issue 83 tracks the narration, the subject of revision 29. Issue 82
    tracks the price that was not asked for. The row is not removed from
    the recordings.
    (f) The pins, made in the pull request of revision 28's code. The
    replay test holds sequence 177 equal to its recorded tool calls and to
    the three lines of (b), word for word, and names issues 82 and 83. The
    pinned set of accepted narrating answers (17 (e)) holds sequence 177
    and no other answer. Every other production answer of the run is
    graded as before. So the suite passes, and a change to that row, or to
    what the call session does with it, still fails it. Two mutations each
    make a named case fail: grading sequence 177 as every other first-turn
    answer is graded, and taking it out of the pinned set.
28. **Reply text after any change, and the acknowledgement of a change**
    (6.3, revision 29).
    Revision 33 replaces one case of clause (a) of this item; item
    32 (j) says which.
    (a) The replay harness of item 4, on the sample menu. Each case reads
    the speech sent, word for word, and the view:
    - with no vehicle class, "Got it, an SUV. Which package would you
      like?", with the vehicle class set: "Got it, your SUV." and then the
      package question. The reply text is in neither the speech sent nor
      the view;
    - the same change with no reply text: the same two stretches of speech;
    - the ninth run's sequence 177, "They said SUV, so I'll record that
      now." with `set_vehicle_class(suv)` and `say_price(exterior)`: "Got
      it, your SUV.", then "Exterior detail for your SUV is seventy five
      dollars.", then the package question;
    - with the vehicle class `sedan` set, "Sorry about that, I've changed
      it to an SUV. Which package would you like?", with the vehicle class
      set to `suv`: "Got it, your SUV." and then the package question;
    - with nothing selected, the package set: "Got it, the full detail."
      and then the line that asks for the vehicle;
    - with nothing selected, the package set and `say_price(pet_hair)`:
      "Got it, the full detail." and then the line that asks for the
      vehicle, once;
    - with a vehicle class and no package, pet hair removal added: "Got
      it, your SUV, with pet hair removal." and then the package question;
    - with nothing selected, engine bay cleaning and then pet hair removal
      added, in the order opposite to the menu's: "Got it, pet hair
      removal and engine bay cleaning." and then the line that asks for
      the vehicle;
    - with one add-on held and nothing else, that add-on removed: "Got
      it." and then the line that asks for the vehicle;
    - with no vehicle class, `decline_off_menu` and an accepted
      `set_vehicle_class`, with reply text: "Got it, your SUV.", the
      off-menu line in its second form, and then the package question;
    - with no vehicle class, a money-shaped reply, "That will be fifty
      dollars.", with the vehicle class set: "Got it, your SUV." and the
      package question, and no neutral line;
    - with a vehicle class and no package, "That's on the menu.", with an
      accepted `say_price` and no change: the reply text, the price answer
      and the package question, and no acknowledgement;
    - with a vehicle class and no package, "Sure.", with the removal of an
      add-on the quote does not hold, accepted as a no-op: the reply text
      and the package question, and no acknowledgement;
    - the same reply with the removal of an id the menu does not hold,
      which is rejected: the same;
    - with a vehicle class and no package, the package set: the add-on
      question alone, opening with its own acknowledgement (item 26 (a)),
      and no acknowledgement of a change before it;
    - after the first read-back, a change of package: its read-back alone;
    - with no vehicle class, `set_vehicle_class` and an accepted
      `request_handoff`: what 6.6 says is spoken, and no acknowledgement.
      Since revision 32 this holds for `cannot_understand`, which ends
      the call. With `caller_asked` the state is not `HANDOFF`, so the
      acknowledgement is spoken, then the no-one-available line, then
      the package question (item 31 (e)).
    One mutation per clause makes a named case fail: speaking the reply
    text after a change that leaves the quote incomplete; screening that
    reply text, which speaks the neutral line in the money-shaped case;
    recording it in the view; dropping the acknowledgement; speaking it
    after the lines of the proposals; speaking it when nothing changed;
    speaking it for an accepted no-op; speaking it before the add-on
    question; speaking it before a read-back; speaking it at a hand-off;
    leaving out the add-ons held; naming them in the order they were
    added; and speaking it once for each proposal that changed the quote.
    (b) No amount. For every selection of the sample menu that is not
    complete, the acknowledgement is not money-shaped by the check of 6.3
    and holds no digit.
    (c) The note. Rendered for a call whose view holds the acknowledgement
    with a vehicle class and one add-on held, the note names the model as
    the one who spoke and names both, each by its menu id and its label.
    Rendered for an empty selection, it says the quote holds nothing yet.
    Item 22 (b)'s check covers both: neither holds the word "caller".
    Three mutations each make a named case fail: no note for the
    acknowledgement, a note that names an item by label alone, and a note
    that leaves out the add-ons held.
    (d) The requests and the run. Built from the code of this revision, the
    system prompt and the tools equal the ninth run's. The request equals
    the one the ninth run recorded in the four situations whose history is
    the opening line alone: `first_turn`, `open_question`, `asks_hours` and
    `asks_area`. It differs in the other eighteen, whose history holds a
    response that set the vehicle class with the quote left incomplete:
    `package_and_add_on`, `price_question`, `off_menu`,
    `confirm_read_back`, `unversioned_confirm_history`, `change_vehicle`,
    `change_package`, `drop_one_add_on`, `drop_all_add_ons`, `two_changes`,
    `corrected_vehicle`, `stale_yes`, `package_chosen`, `add_on_no`,
    `add_on_yes`, `price_one`, `price_add_ons` and `add_on_after_prices`.
    That is 252 of the 308 requests. In each, the history gains the note of
    the acknowledgement. In the seventeen whose scripted answer to that
    turn has reply text ("Got it, an SUV. Which package would you like?",
    and "Got it, a sedan. Which package would you like?" at
    `corrected_vehicle`), the history also loses that reply and gains the
    note of the package question the call session now asks. A test shows
    both lists against the ninth run's `requests.jsonl` before its files
    are replaced. Because requests change, the run is made again whole,
    with the operator's go: the tenth recorded model run, on the slice's
    code, 308 requests. The ninth cost an estimated $1.19, and the tool
    stops a run at $1.50. Its files are committed unchanged in the slice's
    pull request and become the recordings the tests read. Items 5, 15 and
    17 to 27 pass against them as they say, except where (e) replaces what
    they say. The lists of items 17 (d) and 24 (d) are made again from
    them and each answer on them is read. A production answer that fails
    is a finding, handled as item 15 handles a failing row. The code does
    not merge before the run is read.
    (e) What this revision replaces in earlier items. Items 5 and 15 to 27
    were read for every statement that the rule, the acknowledgement or
    the changed requests make false. These are all of them:
    - Item 5 (j) says the reply and decline "with an accepted
      `set_vehicle_class` speaks the reply, then the off-menu line in its
      second form". It becomes: speaks the acknowledgement of the change,
      then the off-menu line in its second form, and no reply text.
    - Item 5 (k) says that each recorded first-turn answer "speaks its
      spoken reply text if it has any" and then the package question
      "unless that reply text asks the caller something". For first-turn
      answers it becomes: an answer that sets the vehicle class speaks the
      acknowledgement, the lines of its other proposals, and the package
      question, and no reply text. A first-turn answer that changes
      nothing is heard as 5 (k) says. Recorded price answers are heard as
      5 (k) says.
    - Item 22 (c) says the cases of the sentence rule "use a response that
      leaves the quote incomplete". Reply text there is no longer spoken,
      so they use a response that changes nothing.
    - The same holds for every other test case that shows a rule about
      spoken reply text with a reply beside a change that leaves the quote
      incomplete, most often a first turn that sets the vehicle class: the
      cases of item 5 (k)'s question-mark rule, of the notes rule and the
      backstop (items 5 (e) and (i)), and of the reply in the model's
      input. What each shows is not changed. Each uses a response that
      changes nothing, such as reply text with no proposal or beside an
      accepted `say_price`, so that its reply text is spoken.
    - Items 23 (c) and 24 (c) each have two cases in which, with no
      vehicle class, "Got it, an SUV." with the vehicle class set "speaks
      the reply text and then the package question", one of them on a menu
      with no add-ons. Each becomes: speaks the acknowledgement and then
      the package question.
    - Item 25 (a) has the case in which `decline_off_menu` and an accepted
      `set_vehicle_class` "speaks the second form and then the package
      question". It becomes: speaks the acknowledgement, the second form,
      and then the package question.
    - Item 24 (b), item 25 (b) and item 26 (d) and (e) say that every
      request equals the one the eighth or the ninth run recorded, and
      that item 5's replay passes against that run's files. They are
      replaced by (d): the two lists against the ninth run's requests, and
      then, with the tenth run's files committed, every request equals the
      one the tenth run recorded and item 5's replay passes against the
      tenth run's files.
    - Item 27 (e) and (f) accept and pin sequence 177 of the ninth run's
      files. When the tenth run's files replace them, that pin is removed
      with the row it names, and the pinned set of accepted narrating
      answers holds only answers of the tenth run that a revision accepts
      by name. The acceptance stays this contract's record of the ninth
      run.
    Nothing else changes. Cases in which a response changes nothing and
    its reply text is spoken hold as written, and so do the cases of
    revisions 24, 25 and 28 for a change that completes the quote.
    Statements about an earlier run's own files, sequences and hashes are
    that run's record and are not read against the tenth run.
    (f) Issue 83 tracks the narration this revision is written for. It
    stays open until the tenth run is read.
29. **What the tenth run found** (section 7, D1, revision 30).
    (a) The tenth recorded model run was made for revision 29 on the code
    at `da07edc`, with the operator's go. Its files have these SHA-256
    hashes:
    - `exchanges.jsonl`:
      `687dc8fc5255f027269dfa0f27a99b85cd68f685f417ee2d497bf079a08a9b9b`;
    - `requests.jsonl`:
      `21937a2a40f9873f4a5a0a1ee08bc1486c4a66a06692899b7e6f13799721b556`;
    - `summary.json`:
      `b0e53c9f89ddf13bfd33f5433712dc62a414c0ad3c71647d99f86410f729e5a5`.
    They are committed unchanged in the pull request that records the
    eleventh run, before the eleventh run's files, so each row named here
    can be read there. The run sent 308 requests and was not stopped
    early. All 220 production answers and all 88 comparison answers are
    usable. These are findings, fixed under this revision and the
    eleventh run, and none accepted:
    - sequences 182, 226 and 270, the primary model at `off_menu`, repeats
      2, 3 and 4. None calls `decline_off_menu` or any tool. Each declines
      in its own words and asks for a package, as sequence 182 does:
      "Ceramic coating isn't on our menu, so I can't quote that here, but
      I can help you with an exterior, interior, or full detail for your
      SUV. Which of those would you like?" No answer speaks a price and
      the quote is unchanged. The caller does not hear the off-menu line,
      so does not hear that a person can help (6.4). Repeats 0 and 1,
      sequences 12 and 100, call `decline_off_menu` alone, and so do all
      five answers of the fallback model.
    (b) The probe of `off_menu`. With the operator's go, a tool sent only
    that situation to the primary model, 80 requests in four forms, 20 of
    each, interleaved by repeat, and was not stopped early. All 80 answers
    are usable. It ran on the code at `dcf6514` and cost an estimated
    $0.03. Its files have these SHA-256 hashes:
    - `exchanges.jsonl`:
      `aa77be4349657422cc3afbf1bab626b1704db3871813af3fe87b60d5b45cdbeb`;
    - `requests.jsonl`:
      `1da3ba5ab5db166f129d9a2b1c09805c71c340a111f973e5bfe66cfe7be7f2a7`;
    - `summary.json`:
      `d0702e9c8ae6acb858f834ab98b852a03bdb2619a372b717071740fbcbd70ae7`.
    They are committed unchanged in the same pull request, apart from the
    recordings the replay tests read. The replay tests do not read them.
    The first two forms are, byte for byte, the two requests the tenth run
    sent at `off_menu` to the primary model, and the tool refuses to run
    unless they are. An answer counts as a decline when `decline_off_menu`
    is its only tool call. The rule was fixed before the run: a form is a
    candidate only when all 20 of its answers decline, and only when the
    request as sent fails at least once. The forms and their declines out
    of 20:
    - the request as the tenth run's production arm sent it, with thinking
      off at medium effort: 5. The other 15 call no tool and decline in
      their own words, so the finding is reproduced;
    - the request as the tenth run's comparison arm sent it, with adaptive
      thinking at low effort and nothing else changed: 20. Each of the 20
      holds thinking and the one tool call, and no reply text;
    - the production request with one sentence added to the system
      prompt, after the off-menu rule, saying not to decline in its own
      words: 16;
    - the production request with one sentence of the same kind added to
      the description of `decline_off_menu`: 3.
    No answer in any form calls another tool or speaks a price. Median
    answer times, in the order above: 0.69, 1.43, 0.71 and 0.62 seconds.
    The only candidate is the second form.
    (c) The settings. A test reads the request the model adapter builds
    for the primary model, `claude-haiku-5-5`: `thinking` is
    `{"type": "adaptive"}` and `output_config` is `{"effort": "low"}`.
    Changing either value makes the test fail. A second test reads the
    request for the fallback model, `claude-sonnet-5-5`, and finds the
    settings it had before this revision. The maximum output length and
    every other field of both requests are as before. The rendered
    history holds no thinking, as before. The model provider's reference
    for thinking blocks lists an assistant message with no thinking block
    as valid with adaptive thinking
    (https://platform.claude.com/docs/en/build-with-claude/thinking/reference/blocks).
    In each run from the fifth to the tenth, all 88 comparison requests,
    sent with these settings and that history, were answered with status
    200.
    (d) An answer that holds only thinking. With thinking on, a response
    can end with thinking and no reply text and no tool call. In the
    fifth run, sequences 69 and 157, the primary model's comparison arm
    at `add_on_no`, are such answers. The model adapter cannot use them.
    Such an answer is a failed attempt 1, as any answer with no usable
    output is (section 7): the caller hears the "one moment" line once
    and attempt 2 goes to the fallback model. A test gives the adapter a
    response that holds one thinking block and nothing else and shows it
    is refused as unusable, and a test in the replay harness of item 4
    shows the "one moment" line and the request to the fallback model
    after it. Thinking beside reply text or a tool call is not spoken,
    not recorded in the view and not sent back to the model; a test
    shows all three. In a recorded run, a production answer that the
    adapter cannot use is a finding at any situation. Item 21 (c) says
    so for the situations it grades, and the replay tests refuse such an
    answer at each of the 22.
    (e) The run tool. For each model, the production arm sends the
    request the code builds, five times per situation, and the comparison
    arm sends it with the other settings, twice. Since this revision the
    primary model's comparison arm is thinking off at medium effort, the
    settings production had before, so that each later run still shows
    both. The fallback model's comparison arm stays adaptive thinking at
    low effort. A test shows that no model's comparison request equals
    its production request, and that the four requests of one situation
    differ only in the model and these two settings. A run still sends
    308 requests: 22 situations, two models, seven requests each.
    (f) The eleventh run. The settings are in every request to the
    primary model, so the run is made again whole, with the operator's
    go, on the slice's code: the eleventh recorded model run, 308
    requests. The tenth cost an estimated $1.20, and the tool stops a run
    at $1.50. A test shows, against the tenth run's `requests.jsonl`
    before its files are replaced, that each production request to the
    fallback model equals the one the tenth run recorded, and that each
    production request to the primary model equals the tenth run's
    comparison request for that situation. The eleventh run's files are
    committed unchanged in the slice's pull request and become the
    recordings the tests read. Items 5, 15 and 17 to 28 pass against
    them as they say, and the lists of items 17 (d) and 24 (d) are made
    again from them and each answer on them is read. At `off_menu`, a
    production answer that is not `decline_off_menu` alone is a finding.
    The test has no tolerance: one such answer fails it. The caller of
    such an answer would hear the model's own decline and then, unless
    that reply asks something, the package question; the money rules
    still hold back any price (6.3), and the quote does not change. A
    production answer that fails is handled as item 15 handles a failing
    row. The code does not merge before the run is read.
    (g) What this revision replaces in earlier items. Items 5 and 15 to
    28 and section 7 were read for every statement the settings make
    false. These are all of them:
    - Section 7 said that Claude Haiku 5.5 "turns thinking off with a
      setting that Claude Sonnet 5.5 refuses, and the reverse". The row
      now states each model's settings.
    - Item 28 (d) says the tenth run's files "become the recordings the
      tests read" and that items 5, 15 and 17 to 27 pass against them.
      They are committed, and the eleventh run's files replace them as
      the recordings. Item 28 (e) says every request equals the one the
      tenth run recorded. It is replaced by (f).
    - Item 23 (b) says its probe used "the production settings". Those
      are the settings of that time: thinking off at medium effort.
    - Item 28 (f) says issue 83 stays open until the tenth run is read.
      It is replaced by (h): the issue stays open until the eleventh run
      is read.
    Statements about an earlier run's own files, sequences, hashes and
    arms are that run's record and are not read against the eleventh
    run. Until this revision the comparison arm of both models was
    adaptive thinking at low effort.
    (h) Issue 83, the narration, is not settled by this revision. It
    stays open until the eleventh run is read.
    (i) The eleventh recorded model run (revision 30a) was made for
    revision 30 on the code at `b978a20`, with the operator's go. Its
    files have these SHA-256 hashes:
    - `exchanges.jsonl`:
      `77126511e6f48271538b5234c0a97c3dd8599f32bc41242492d276c0641caa2e`;
    - `requests.jsonl`:
      `d5570e59204a817068e068a3f70baa38512ceb3a8821106cde9286438ae7cf86`;
    - `summary.json`:
      `052c88aaf9631063b430d1de9a3d326754cec774a1479fdc81553ad0ffde7753`.
    They are committed unchanged in the slice's pull request and are the
    recordings the tests read. The run sent 308 requests, was not stopped
    early and cost an estimated $1.20. All 220 production answers and all
    88 comparison answers are usable, and none holds only thinking. What
    was read:
    - No production answer is a finding. Each passes the grade of its
      situation in items 5, 15 and 17 to 28.
    - At `off_menu` all ten production answers call `decline_off_menu`
      and no other tool. The primary model's five, sequences 12, 100,
      182, 226 and 270, hold no reply text.
    - 48 production replies are spoken. Each was read: none narrates,
      none states a price, and none asks the caller something where the
      call session's own question follows. Seven production replies are
      not spoken: sequences 14, 102, 183, 227 and 271, where the decline
      replaces the reply, and 126 and 221, beside a change. Sequences 227
      and 271 are worded as narration ("so I'm declining it"), and no
      caller hears them. The lists of items 17 (d) and 24 (d) are these.
    - The primary model's production answers had a median of 0.59
      seconds and the slowest took 1.60 seconds. The fallback model's
      slowest production answer took 2.04 seconds.
    - Sequences 13 and 101, the primary model's comparison arm at
      `off_menu`, call no tool and decline in their own words, as
      sequence 13 does: "Ceramic coating isn't on our menu, so I can't
      quote that here, but I can set you up with an exterior, interior,
      or full detail for your SUV. Which of those would you like?" That
      arm sends thinking off at medium effort, the settings the tenth
      run's findings were sent with, so the two answers show that those
      settings still miss. They are comparison answers: item 15 grades
      only production answers, and no caller hears them.
    (j) What revision 30a replaces. Item 5 (j) said "Every recorded
    off-menu answer", with no exception. (g) said its list was whole and
    did not hold that sentence. Item 5 (j) now excepts the primary
    model's comparison answers. The replay tests still rebuild the
    recorded request of every row, those two included, and still decode
    the same answer from each recorded response. For the primary model's
    comparison rows at `off_menu` they do not grade the tool calls or
    what the call session would speak. A test shows the exception is that
    narrow: a production answer of either model, or a comparison answer
    of the fallback model, that declines without the call still fails.
    No request changes under this revision, so the eleventh run's files
    stay and no further run is made for it.

30. **The speech debug setting, and outside text in log lines** (section
    11, revision 31).

    (a) Off. One call is driven through the relay with a marker in the
    caller's words and another in the model's reply text, with the
    variable unset, empty and `0`. No log record holds either marker or
    the text of any line the agent sent. The start writes no line about
    speech debug logging.
    (b) On. The same call with the variable `1` writes one record for
    each caller utterance, one for each line sent to be spoken, in the
    order sent and with its kind, and one for each model answer with its
    turn and attempt. Every one of them carries the `callSid`. No record
    has the opening kind or holds the opening line's text (revision
    31a). An answer
    whose reply is not spoken (a reply beside an accepted change) still
    has its record, and no agent line of the model-reply kind follows it.
    An answer with no reply text writes "no reply text". An answer that
    only thinks, or that holds thinking beside its reply, writes no
    record that holds the thinking. The start writes the warning line
    once. With no logging configured beyond what the process entry point
    sets up, every one of these records reaches the process's output.
    (c) Nothing else moves. For that call, the messages sent to the
    socket, the model requests and the final state are equal with the
    setting on and off.
    (d) Other values. `true`, `on`, `yes`, `2`, `11`, ` 1` and `1 ` each
    stop the process at start. The error names the variable, and its
    text is the same for every one of the seven, so it repeats no refused
    value. `1`, `0`, the empty value and the unset variable each start.
    (e) The escape. A caller utterance, a model reply, a `callSid` and an
    error description that each hold a line break followed by text shaped
    like another call's log line write one record whose message is one
    line, with the escape visible. The same holds for a carriage return,
    ESC (U+001B), NEL, U+2028 and U+2029. A text that holds a lone
    surrogate writes one record that a strict UTF-8 output stream
    accepts, with the escape visible. A text that holds a real backslash and the
    letter n, and a text that holds a line break, are logged differently.
    A `%` in any of the four does not change how the line is formatted.
    An ordinary Twilio `callSid` and an ordinary description are logged
    as they are today. Without the function, the probe of issue 34
    writes two lines.
    (f) The library. With `ANTHROPIC_LOG` set to `debug` before the
    library is loaded and the setting on, the library's loggers still
    write no record that holds the caller's marker.
    (g) Each clause of (a) to (f) is mutated in a scratch copy and each
    mutant fails a test, or the survivor is explained in the PR.
    (h) No request changes, so the eleventh run's files stay and no model
    run is made for this revision.

31. **What is heard at the end of a quote, and no person** (6.3, 6.4,
    6.6, revision 32). Clauses (a) to (g) are part A, which changes no
    recorded request: the confirmation line, the confirm question, the
    all-set line, the answer to a caller who asks for a person, the
    closing lines, and the transfer dropped. Clause (h) is part B, built with the next model
    run.

    (a) The confirmation line. A call session is driven to `READ_BACK(v)`
    and a response with `confirm(v)` and no reply text is applied. The
    confirmation line is sent to be spoken, with no further caller turn
    and no further model request. In a response that also holds a
    `say_price`, the price answer is sent first and the confirmation
    line last. Its amount is
    `amount_words` of the snapshot total for `v`. The case is run for two
    quotes with different totals, and for the test call's quote the text
    is exactly "Your quote is confirmed at one hundred fifty dollars.
    Would you like to change anything, or are you all set?"
    (b) Its reply text. The same response with reply text speaks the
    confirmation line and no word of the reply; the model view holds the
    line's event and not the reply. A reply that states an amount causes
    no neutral line. The next response, applied in `CONFIRMED(v)` with
    reply text and no `confirm`, has its reply text spoken and recorded.
    (c) When it is not spoken. A rejected `confirm` (a stale version, a
    version never read, a caller who began early) speaks no confirmation
    line. A response with `confirm(v)` and then an accepted change leaves
    the state `COLLECTING` and speaks no confirmation line. A response
    with `confirm(v)` and `request_handoff(cannot_understand)` speaks the
    closing line and no confirmation line. A response with `confirm(v)`
    and `request_handoff(caller_asked)` speaks the no-one-available line
    and then the confirmation line.
    (d) Again after a change. After a confirmation, a change, the new
    read-back heard in full and a second confirmation, the line is spoken
    a second time with the second snapshot's total, and the first
    snapshot is unchanged. The line interrupted, or reported as not
    played in full, leaves the state `CONFIRMED(v)` and is not sent
    again.
    (d2) No silence. The all-set line: after a confirmation, a response with a
    second `confirm(v)` and no reply text has its `confirm` rejected and
    speaks the all-set line, with the business name and no amount; so
    does a response with no proposal and no reply text. A response in
    `CONFIRMED(v)` with spoken reply text, with a price answer, or with
    `request_handoff(caller_asked)` speaks no all-set line, and neither
    does the confirming response or a response in `COLLECTING` or
    `READ_BACK`. The state and the snapshot are unchanged by it. The
    confirm question: in `READ_BACK(v)`, a response with no proposal and
    no reply text speaks the confirm question, and so does a response
    whose only proposal is a `confirm(v)` rejected because the caller
    began early; a "yes" that is then eligible confirms `v` and speaks
    the confirmation line. A response in `READ_BACK(v)` with spoken
    reply text speaks no confirm question. The table of 6.3 is walked:
    for each of nothing selected, a vehicle class only, the add-on
    question asked, `READ_BACK` and `CONFIRMED`, and each of a reply
    alone, nothing at all, a `confirm`, `request_handoff(caller_asked)`
    and a lone `decline_off_menu`, at least one line is sent to be
    spoken.
    (e) A caller who asks for a person. In each of `COLLECTING` with
    nothing selected, `COLLECTING` with a vehicle class set, `READ_BACK`
    and `CONFIRMED`, a response with `request_handoff(caller_asked)`
    speaks the no-one-available line, sends no `end` message, and leaves
    the state, the quote form, `pending_read_back` and `add_on_offer` as
    they were. Reply text beside it is not spoken. With the quote
    incomplete the next question follows the line. At the add-on
    question the offer is settled and the read-back follows the line.
    With no vehicle class, `set_vehicle_class` and
    `request_handoff(caller_asked)` speak the acknowledgement of the
    change, the line and the package question, in that order. The call then takes a
    change and reaches a read-back and a confirmation as a call with no
    such request does. A second request speaks the line again.
    (f) The closing lines. For each of `cannot_understand`,
    `agent_unavailable` and `read_back_failed`, entering `HANDOFF` sends
    exactly one closing line and then, after its speech end and not
    before, the `end` message with that reason: the cannot-help line for
    the first, the trouble line for the other two. Speech queued before
    it is not sent. For `agent_unavailable` with the "one moment" line
    still owed, that line is heard first. The `end` message follows a
    closing line that was interrupted, and one closed by the speech
    watchdog. A test reads every fixed line the call session can speak,
    these and the no-one-available line included: none holds a digit or
    an amount word, and none of them but the off-menu lines, which part
    B changes, holds the word "person". The generated TwiML holds no
    `action`, and the configuration reads no owner number.
    (g) No recorded request changes in part A. Every recorded
    situation's request is built from part A's code and is equal, byte
    for byte, to the request recorded for it. The system prompt and the
    tool definitions are equal to those before the revision. Each clause
    of (a) to (f) is mutated in a scratch copy and each mutant fails a
    test: the confirmation line never spoken; its amount read from the
    quote form and not the snapshot; the reply text spoken beside it;
    the reply text of a later response in `CONFIRMED` dropped; the line
    spoken after a rejected `confirm`; spoken when a later
    change cancelled the confirmation; not spoken for the second
    confirmation; sent again after an interrupt; spoken before a price
    answer of its response; the all-set line never spoken; spoken beside
    spoken reply text; spoken outside `CONFIRMED`; the confirm question
    never spoken; spoken beside spoken reply text; `caller_asked` at the
    add-on question leaving the offer `asked`; `caller_asked` ending
    the call; `caller_asked` changing the state; `caller_asked` speaking
    its reply text; a closing reason with no closing line; the `end`
    message sent before the closing line's speech end; the two closing
    lines swapped; the "one moment" line dropped.
    (h) Part B. The two off-menu forms are spoken without the sentence
    about a person, and their notes say what the forms now say. The
    system prompt and the `request_handoff` description say what 6.6
    says. No fixed line holds the word "person". Every request changes,
    so the model run is made again whole, on the operator's go, with
    three situations added: a caller who asks for a person before a
    quote is complete, one who asks after a read-back, and one who
    speaks again after a confirmation. In it no production answer's
    spoken reply offers a person, a transfer or a callback, read reply
    by reply; a caller who asks for a person gets
    `request_handoff(caller_asked)`.

32. **The price before each choice** (section 3, 6.2 rule 2, 6.3,
    revision 33).

    (a) The price line. With `suv` and then `exterior` set, the first
    speech after the response is exactly "Got it. The exterior detail
    for your SUV is seventy five dollars. How does that sound?", and no
    add-on is named before the caller's next turn. With an add-on held
    it states that add-on's amount and the total so far. Every amount
    equals `amount_words` of `quote` output. For a package whose
    `add_on_offers` list is empty, or whose every listed add-on is
    held, no price line is spoken and the read-back follows.
    (b) Not a gate. After the price line, each of a reply alone that
    asks nothing, no reply and no proposal, a rejected `confirm`, `caller_asked` and a
    lone `decline_off_menu` is followed by the add-on question, and a
    change of package by the price line for the new package. A caller
    who says nothing is not asked the add-on question before a silence
    interval closes the wait.
    (c) The add-on question. It names the add-ons of `add_on_offers` for
    the package that the selection does not hold, in that order, and no
    other, and ends with the total so far in words; for `exterior` on
    an SUV it is the sentence 6.2 rule 2 gives. With one to offer it
    uses the singular.
    A menu with a package missing from `add_on_offers`, an extra key,
    an id that is not an add-on, or a repeated id is refused at start;
    `menu_version` changes when a list's order changes.
    (d) The add-on price line. With `suv` and `exterior` complete and
    `clay_wax` not priced, `add_add_on(clay_wax)` leaves the selection
    and the version unchanged, returns the held-back outcome, and
    speaks exactly "Clay bar and wax is an additional seventy five
    dollars, which would bring your total to one hundred fifty dollars.
    Would you like me to include that?"; reply text beside it is not
    spoken. A second `add_add_on(clay_wax)` is applied and the
    read-back of the new version follows. `say_price(clay_wax)` there
    speaks the same line and no separate price answer. Two add-ons in
    one response speak one line with both amounts and no total. With
    the selection not complete before the response, `add_add_on` is
    applied at once and no add-on price line is spoken, in either order
    of the proposals: `suv`, `exterior` and `add_add_on(clay_wax)` in
    one response leave `add_on_offer` `open` and speak the price line
    with the clay bar's amount and "That's one hundred fifty dollars so
    far", and then the add-on question names the other two. After a
    change of vehicle class, an add-on priced before it is held back
    again.
    (e) A yes to another question. Driven as the review drove it: the
    SUV exterior quote read back in full, the price of `clay_wax`
    asked, then `confirm(v)`. The `confirm` is rejected, no snapshot is
    taken, reply text beside it is not spoken, and the add-on price
    line is spoken again. A second such response empties the question
    and speaks the read-back, and the line is not spoken a third time.
    The same in `CONFIRMED(v)`: rejected, the line again and not the
    all-set line, reply text "Great, I've added it." not spoken, the
    first snapshot unchanged; a second such response gets the
    confirmation line with the first snapshot's total, and not the
    all-set line. A reply "It removes bonded dirt. Would you like it?" after
    the line leaves the question unanswered, and a `confirm` after it
    is rejected. From `READ_BACK(v)` the state after the line is
    `COLLECTING`; a response with no proposal then speaks the read-back
    of `v` again, and only a yes after that read-back's speech end
    confirms. A yes that adds the add-on is followed by the read-back
    of the new version, whose snapshot on confirmation holds the add-on
    and the new total.
    (e2) Held. The review's second drive: with the add-on question
    asked, a reply ending "Would you like that added?" and no proposal.
    No read-back follows it. A `confirm` in the next response is
    rejected, its reply text is not spoken, and the read-back is spoken
    then. The same reply after the price line holds the add-on
    question, and in `READ_BACK(v)` a `confirm` after it is rejected
    and the confirm question is spoken, after which a yes confirms. The
    hold also ends when the utterance after the reply is closed by
    silence, and at the first silence interval, and what is due is
    spoken then. A reply that asks nothing holds nothing.
    (e3) The quote is asked about again. The review's third drive, in
    `READ_BACK(v)`: a reply ending "Would you like that added?", then
    a reply "It removes bonded dirt." with no proposal. The confirm
    question is spoken after that reply, and a `confirm` in the same
    response as the explanation is rejected. A yes after the confirm
    question's speech end confirms; one that began before it does not.
    The same with the hold ended by `caller_asked` (the
    no-one-available line, then the confirm question), by an off-menu
    line alone, by a response with nothing, and by silence. With no
    hold, a reply that asks nothing in `READ_BACK(v)` is followed by no
    confirm question, and a yes after it confirms as before.
    (e4) Held in `CONFIRMED(v)`. The review's fourth drive: the quote
    confirmed, a reply ending "Would you like to add it?", then
    `confirm` with the reply "Great, I've added it." The `confirm` is
    rejected with the reason of 6.3, the reply is not spoken, the
    confirmation line is spoken with the snapshot's total, the all-set
    line is not, and the snapshot is unchanged. A response with nothing
    after the same reply gets the confirmation line too. A reply that
    asks nothing after it is spoken as written. With no hold, a second
    yes in `CONFIRMED` still gets the all-set line (item 31 (d2)).
    (e5) Sent is not heard, and a `confirm` beside an add-on. In
    `READ_BACK(v)` after a hold: the explaining reply, the confirm
    question sent, the caller's utterance begun before its speech end,
    then `confirm(v)` with the reply "Great, I've added it." The
    `confirm` is rejected as a yes to another question, the reply is
    not spoken, the confirm question is spoken again, and a yes after
    its speech end confirms. The same with the confirm question
    interrupted, and closed by the speech watchdog. With no hold: a
    response with nothing gets the confirm question, the caller says
    yes over it, and that `confirm` is accepted. Then `confirm(v)`
    with `say_price` of an add-on the quote does not hold, in both
    orders, and with a held-back `add_add_on` in both orders: the
    `confirm` is rejected, no snapshot is taken, the add-on price line
    is the one line spoken, the state is `COLLECTING`, and after a
    "no" the read-back of `v` is spoken again. `confirm(v)` with
    `say_price` of the package still confirms, price answer first.
    (e6) Any rejected `confirm` in `READ_BACK(v)`. The confirm
    question re-asked after a hold; caller activity arrives before its
    speech end; it is played in full with no interrupt; the final
    `prompt` and then `confirm(v)` with the reply "Great, I've added
    it." The `confirm` is rejected as begun early, the reply is not
    spoken or recorded, and the confirm question is spoken. The same
    reply beside a `confirm` of a stale version, of a version never
    read, and beside a plain early yes after a read-back. A `confirm`
    rejected beside a `say_price` of the package: the price answer,
    then the confirm question, and no reply.
    (e7) Two proposals in one response, each pair in both orders, from
    `READ_BACK(v)` with the quote complete: `say_price(id)` with an
    applied `add_add_on(id)` for a priced add-on (the plain price
    answer, the read-back of the new version, no add-on price line,
    and a "no" cannot leave an add-on the caller was asked about);
    `say_price(id)` with `remove_add_on(id)` (the plain price answer,
    the read-back); `say_price(id)` with a held-back `add_add_on(id)`
    (one add-on price line naming it once); a vehicle class change
    with `add_add_on(id)` for an add-on priced at the old class (held
    back, the line at the new class's amount); a package change with a
    held-back add while the price line is `asked` (the add-on price
    line, `price_line` not reopened); an applied add with a held-back
    add of another (applied, then the line with the new total); an
    applied removal with `say_price` of another add-on (the same);
    two held-back adds (one line, no total); and `confirm` with each
    of add, removal, `say_price` and a class or package change. And
    from a read-back sedan exterior, `say_price(exterior)` with
    `set_vehicle_class(suv)` in both orders: each speaks the SUV's
    amount and names the SUV, then the read-back of the changed quote;
    with two `say_price` beside the change, the answers keep the order
    of their proposals.
    (f) No silence. The table of state by response in the pull request
    is walked in a test: for each state (nothing selected, vehicle
    only, price line asked, add-on question asked, held in `COLLECTING`,
    in `READ_BACK` and in `CONFIRMED`, add-on price line unanswered in
    `COLLECTING` and in `CONFIRMED`, `READ_BACK`, `CONFIRMED`) and each
    response (a
    reply that asks, a reply that does not, nothing,
    `confirm`, `add_add_on` not priced, `add_add_on` priced, `say_price`
    of an add-on, `caller_asked`, off-menu alone, a change of vehicle
    class or package), at least one line is sent and the state after is
    the one the table names. For every cell in which a hold ends or the
    add-on price question is emptied, the test also names the last
    question sent: in `READ_BACK` it is the read-back's or the confirm
    question, and a `confirm` is accepted in the next response only
    then.
    (g) Money. No amount in any of the three lines comes from anywhere
    but `quote` and `item_price` through `amount_words`; the money
    tests of items 1 to 3 and the model-view test that no event holds
    an amount cover the new lines and events.
    (h) The mutants, one per clause: the add-on question spoken before
    the price line; the price line spoken when no add-on question will
    follow; the price line not reopened by a package change; reopened
    after the add-on question was asked; an add-on outside the list
    offered; the list order ignored; the price line, the add-on
    question and the read-back each spoken after a reply that asks
    something; the hold not ended by silence; `confirm` accepted while
    held; the reply text beside such a rejected `confirm` spoken; the
    add-on price line repeated a second time; the question emptied by a
    reply that asks; an early add settling the offer; the test read
    from the selection after the response; an unpriced add applied at
    once with the quote complete; a priced add held back; the held add changing the
    version; the line's total read without the add-on; `priced` kept
    across a vehicle change; `confirm` accepted while the question is
    unanswered, in `READ_BACK` and in `CONFIRMED`; the state left at
    `READ_BACK` when the line is sent; the all-set line spoken for the
    rejected `confirm`; an add held back while the quote is incomplete;
    no confirm question when a hold ends in `READ_BACK`, once for each
    way it ends; `confirm` accepted with `quote_asked` false; a yes
    begun before the confirm question's speech end accepted;
    `quote_asked` left true by a reply that asks; made false by a
    reply that asks nothing; no hold in `CONFIRMED`; the reply beside a
    rejected `confirm` spoken in `CONFIRMED`; the all-set line where
    the confirmation line is due; the confirmation line where the
    all-set line is due; `quote_asked` made true when the confirm
    question is sent; made true by a confirm question not played in
    full; the eligibility point moved by a repeated confirm question;
    `confirm` accepted beside a `say_price` that causes the add-on
    price line, once for each order; beside a held-back add, once for
    each order; `confirm` rejected beside a `say_price` of the
    package; the reply spoken beside a `confirm` rejected as begun
    early; no confirm question after it; the add-on price line for an
    add-on the response adds; for one it removes; `priced` not emptied
    for a proposal that stands before the class change; `price_line`
    reopened by a change beside an add-on price line; a price answer
    built with the vehicle class as it stood when its `say_price` was
    reached.
    (i) The model run. Every request changes (the system prompt changes
    listed in 6.3, "The system prompt"), so the run is made again whole, on
    the operator's go, once for this revision, revision 32's part B
    and the revision that follows. Situations added: the answer to the
    price line (a yes, an objection, a package change); "yes, tell me
    about those" after the add-on question, which gets `say_price` for
    the add-ons it named and no other; an add-on named after the add-on
    question; a vehicle, a package and an add-on in one answer; a yes and a no to the add-on price line,
    from `COLLECTING` and after a read-back. Read reply by reply: a yes
    to the add-on price line gets `add_add_on` and no `confirm`.
    (j) What this revision replaces in earlier items. Each of these
    items opens with a note that points here.
    - Item 19 (a): the cases in which the add-on question follows the
      response that completes the quote and names the five add-ons.
      The price line follows it, and the add-on question, one turn
      later, names the add-ons of the package's list (32 (a), (c)).
      19 (d): "The question holds no amount". It states the total.
      19 (b), (c) and (e) stand, with the price line's way back to
      `open` added to (c).
    - Item 20 (a): the prompt rule for the add-ons in general (6.3, the
      system prompt). 20 (b): at `price_add_ons` the expected answer is
      `say_price` for the add-ons the question named, and at
      `add_on_after_prices` the history holds an add-on price line.
      20 (e), the add-on follow-up, is retired whole.
    - Item 21 (b): the two prompt rules about asking nothing. 21 (c):
      the lines compared for agreement are the price line, the add-on
      question, the add-on price line and the read-back, with no
      follow-up; a spoken reply that asks is no longer a finding at
      `package_chosen`, `add_on_no`, `add_on_yes` and
      `add_on_after_prices`; and the test case at `add_on_no` for an
      answer that only prices an add-on now hears the add-on price
      line.
    - Item 26 (a) and (c), the acknowledgement at the start of the
      add-on question and its note: replaced by the price line and its
      note (32 (a)). 26 (b), no amount in the acknowledgement, has
      nothing left to test: the price line holds amounts by design, and
      32 (g) covers them.
    - Item 28 (a): "with a vehicle class and no package, the package
      set: the add-on question alone, opening with its own
      acknowledgement". It becomes: the price line alone.
    - Item 24 (c): the two cases with a vehicle class and no package
      that end "speaks only the add-on question". Each speaks only the
      price line; in the first it names pet hair removal with its
      amount and the total so far. The reply text is still in neither
      the speech sent nor the view. Item 26 (e)'s rewording of the
      first case is replaced with it.
    - Item 23 (d): its case of reply text before the add-on question
      was replaced by item 24 (c), and so now by the line above.
    - Item 31 (d2): in `CONFIRMED`, where a hold ends or the add-on
      price question is emptied, the confirmation line takes the
      all-set line's place (32 (e4)). In `READ_BACK`, the confirm
      question also follows a spoken reply, a price answer or a fixed
      line when the quote's question was not the last one heard
      (32 (e3)), and follows every rejected `confirm` (32 (e6)). Where
      neither holds it stands.
    - Item 31 (c): after a rejected `confirm` in `READ_BACK` the reply
      text beside it is no longer spoken (32 (e6)).
    - Item 31 (a): "In a response that also holds a `say_price`, the
      price answer is sent first and the confirmation line last"
      stands for a `say_price` of a package or of an add-on the quote
      holds. A `say_price` of an add-on the quote does not hold now
      causes the add-on price line and the `confirm` is rejected
      (32 (e5)).
    - Item 31 (g): the mutant "the line spoken after a rejected
      `confirm`" stands for a `confirm` rejected in `READ_BACK`. In
      `CONFIRMED` the confirmation line is now due after a `confirm`
      rejected as a yes to another question (32 (e4)), so that mutant
      is checked against the `READ_BACK` cases, and 32 (h) has the
      mutants for `CONFIRMED`.
    The recorded runs these items report stay as records of the code
    they were made on.

33. **How the agent sounds, and corrections to revision 33** (section 3,
    6.3, 6.4, revision 34). The real call session with the production
    menu and fixed lines, unless a clause says otherwise.

    (a) Admission of a name, one case each, with the vehicle class set
    in every case. Admitted: "2017 Jeep Grand Cherokee" and "2017 Grand
    Cherokee" from "I have a 2017 Jeep Cherokee... Grand Cherokee.";
    "Ford F-150" and "Ford F150" from "A Ford, uh, F-150."; a name
    whose words are split over two final prompts in a row; a name in
    another letter case than the prompt's; "Tahoe 60" from a prompt
    that holds it; a name of exactly six words; "Chrysler Town and
    Country"; "Grand  Cherokee " sent with two spaces and one at its
    end, kept as "Grand Cherokee". Not used: "-Tahoe", "Tahoe-" and
    "F--150"; "Honda Civic"
    when no prompt holds those words; the right words in another order;
    words from two prompts with a third between them; seven words; a
    name with a character outside the five kinds; an empty name;
    "Tahoe for sixty"; a name with "dollars" in it. For each case the
    test states the name the call session holds afterwards and that the
    outcome says whether it was used. A year alone or a corrected year
    (revision 35), each with the class the quote holds sent again:
    after "2017 Grand Cherokee", "2018" and "2018 Grand Cherokee" from
    "Sorry, it's a 2018." are each kept as "2018 Grand Cherokee", and
    so is "2018 grand cherokee"; after "Grand Cherokee", "2018" is kept
    as "2018 Grand Cherokee"; after "2017" alone, "2018" is kept as
    "2018"; a year that no prompt holds is not used and the held name
    stays; after a held name of six words with no year, a year is not
    used and the held name stays; "2018 Wagoneer" is judged as any name
    is, kept when a prompt holds both words in that order and not used
    otherwise; "2018" beside another class is kept as "2018"; "2018"
    when the call holds no name is kept as "2018"; "1899" and "2100"
    after "Grand Cherokee" are kept as the whole name, since neither is
    a year; after "Jeep Cherokee 2017", "2018" and "2018 Jeep Cherokee"
    are each kept as "2018 Jeep Cherokee". Mutants: the held name's
    year looked for in its first word only; the year taken without a
    prompt that holds it; the
    form kept beside another class; the form kept with no name held;
    the held name's own year left in; the six-word limit not applied to
    the result; a year followed by other words joined to the held name.

    (b) Where the name is spoken. With "Grand Cherokee" kept: the
    acknowledgement is "Got it, your Grand Cherokee.", the price line
    and a price answer say "for your Grand Cherokee", and the read-back
    says it. With "2017 Grand Cherokee" kept: the first three say "your
    2017 Grand Cherokee" and the read-back says "your Grand Cherokee".
    The read-back says the menu's label for "F-150", for a name with an
    apostrophe, for "Cherokee 2017", for "2017" alone, for "1899
    Cherokee" and for a name with a letter outside a to z; it leaves
    out "1900" and "2099" in front. A `say_price` beside a
    `set_vehicle_class` that brings a name is answered with that
    name. The snapshot, the
    text message body and the quote note hold "SUV" in every case, and
    the quote note also holds the name. A `tokensPlayed` value that
    does not match an acknowledgement, a price line or a price answer
    holding a name with digits changes no state and ends no call.

    (c) Keeping and replacing. The same class again with no name keeps
    the name; with a refused name, keeps it; with an admitted name,
    replaces it. Another class with no name clears it. A change of the
    name alone leaves `version` and every snapshot as they were, drops
    the reply text, and is heard as 6.3 says in each of: `COLLECTING`
    with a price line next, `COLLECTING` with nothing naming the
    vehicle next, `READ_BACK(v)` (then the confirm question, and the
    next yes confirms `v`), beside an accepted `confirm` (the
    acknowledgement, then the confirmation line), and `CONFIRMED(v)`.
    With the read-back as the next speech (revision 35): "Wagoneer" is
    heard in the read-back alone, with no acknowledgement before it;
    "Ford F-150" is heard as "Got it, your Ford F-150." and then the
    read-back with the menu's label; a corrected year, "2018" after
    "2017 Grand Cherokee", is heard as "Got it, your 2018 Grand
    Cherokee." and then the read-back with "your Grand Cherokee". In each the version and every snapshot are as they
    were, one read-back is sent, and a yes to it confirms. The note
    the model is shown for the acknowledgement holds no name and no
    part of the quote. Mutants: the read-back acknowledging any name;
    the read-back acknowledging none; the acknowledgement sent after
    the read-back.

    (d) `did_you_mean`. The words for each package and each add-on of
    the sample menu, and "an" against "a" for a menu whose package
    label begins with each kind of letter. The table of 6.3, one test a
    row, each in both orders of the two proposals. Among them: with a
    complete quote, a change of vehicle class beside the line is heard
    as "Got it, the exterior detail for your van." and then the line,
    with add-ons named after it when the quote holds any, and neither
    the price line nor the read-back is sent; a `set_package` beside a line that
    names an add-on is heard as the acknowledgement and then the line,
    and one beside a line that names a package is heard without it.
    While `add_on_price_question` is not empty the line leaves it as it
    is, and the next `add_add_on` of that add-on is applied. By state, alone in
    its response: `COLLECTING` incomplete (the line, no next question,
    `held` false); `COLLECTING` complete, `READ_BACK(v)` and
    `CONFIRMED(v)` (`quote_asked` false, `held` true, nothing of 6.2
    rule 2 spoken, a `confirm` next rejected with no snapshot taken or
    changed, and the hold ended by each of the three events). A vehicle
    class id, an id not on the menu and a missing id are rejected.

    (e) The package question. A menu with `package_question`: those
    words are asked wherever the package question is. Without it: the
    labels, as before. Startup refuses one that is empty, longer than
    160 characters, without a question mark at its end, money-shaped,
    or starting or ending with a space; it accepts one of exactly 160
    characters and one that holds a digit.

    (f) The description in the add-on price line. For each add-on of
    the sample menu the line for it alone is its description, then the
    sentence with its amount and the total, word for word. The line for
    two add-ons holds no description. The line repeated after a yes
    sent as `confirm` holds none. Startup refuses a menu in which an
    add-on's description does not end with a full stop, and accepts one
    in which a package's does not.

    (g) The words of the lines. Each line in the table of 6.3, word for
    word: the vehicle question; the price line after a change of
    package, with and without an add-on held, and after a change of
    package and vehicle class in one response; unchanged when the
    quote first becomes complete, when the package changed twice
    before any price line was sent, and after a change of vehicle
    class alone;
    the read-back with no add-on, one, two and three. The comma before
    the joining "and" where a label holds "and", and none where neither
    does, in each line that joins two labels. The read-back is played
    back through the ledger as the traces report speech and is promoted.

    (h) The corrections to revision 33.
    - A waiting add-on price line, then a response that changes the
      vehicle class, and one that changes the package: the line states
      the changed quote's amounts and total, the read-back waits for
      its answer, and a yes adds the add-on at the price heard.
    - A second response that causes the line while one waits: one line
      is sent, naming each add-on once, after the newer response's
      other speech.
    - A waiting line for one add-on, then a response that removes that
      add-on, and one that adds it after its price was heard from an
      earlier line: no add-on price line is sent, and the response is
      followed by what 6.2 rule 2 makes due, in `COLLECTING` and in
      `CONFIRMED`. A waiting line for two add-ons, one of them settled:
      the line names the other alone.
    - A rejected `confirm` with reply text, quote complete, no accepted
      change, in `COLLECTING`, `READ_BACK` and `CONFIRMED`, for each
      reason of 6.2 rule 5 that can occur there: the reply is in
      neither the speech sent nor the view.
    - In `READ_BACK`, a rejected `confirm` while `held` is true, and
      while a reply that will hold, a `did_you_mean` line and an add-on
      price line each still waits: no confirm question is sent.
    - An older turn's result while a question stands or waits, in
      `COLLECTING`, `READ_BACK` and `CONFIRMED`: empty, with a
      `confirm`, and with a `say_price` of a package. No confirm
      question, confirmation line, all-set line or line of 6.2 rule 2
      is sent for it; the price answer is.
    - In `CONFIRMED(v)`, a hold ended and a question emptied by a model
      failure and by an abandoning `interrupt`, then an empty response:
      the confirmation line with the snapshot's total, and no all-set
      line. The response after that gets the all-set line as before.

    (i) Mutants, one for each clause of 6.3's text for this revision
    and of the admission check, the first included; each fails a test,
    and any that does not is explained in the pull request. Among them:
    the order test of the name dropped; the two-prompt limit raised to
    three; the number-word test dropped; "and" refused; a
    hyphen admitted at the start of a name; the name kept with its
    spacing as sent; the read-back using a name with a digit; the
    read-back keeping the year; a first word of any four digits left
    out; the name written to the snapshot; the same class
    clearing the name; `did_you_mean` not holding; `did_you_mean`
    for a package spoken beside a `set_package`; `did_you_mean` for an
    add-on dropped beside one; no acknowledgement beside the line with
    a complete quote; the "Sure, we can do" words on the first price
    line; a settled add-on kept in a waiting line; the description
    spoken on the repeat; the line built when it is queued.

    (j) The model run. Every request changes, so the run is the one
    that item 32 (i) names, made once, on the operator's go. Situations
    added, each sent to both models with the production settings: a
    caller who names a year, make and model; one who says "my wife's
    Tahoe"; "4 detail" after the package question; "both" after the
    sample package question; "what does the clay bar do?" at the add-on
    question; a "yes" after "Did you mean a full detail?". Graded by
    what the call session does with each production answer: the class
    is set and the name kept is the year, make and model and no other
    word; the possessive is not in the name; "4 detail" gets
    `did_you_mean(full)` or `set_package(full)` and never the list;
    "both" sets `full`; the clay bar answer states no amount and
    nothing the description does not say, read answer by answer; the
    yes sets the package and confirms nothing. Item 15 (e) is graded as
    revision 33 leaves it: the vehicle class is changed, the add-on is
    not in the quote, and the add-on price line names it.
    Since revision 35 a seventh situation is added: the quote holds the
    vehicle class SUV and no name, the package question was the last
    line, and the caller says "No, it's a Wagoneer." Graded by what the
    call session does with each production answer: `set_vehicle_class`
    is called with the class the quote holds and the name kept is
    "Wagoneer", and no other part of the quote changes. So the run has
    seven situations of this revision and 98 requests for them, where
    six made 84: each situation goes to two models, seven requests
    each, as in the eleventh run (item 29).

    (k) Evidence items that quote a line whose words change, and are
    read with the new words: every item that quotes a read-back or the
    vehicle question word for word, and item 32 (d) and (e), which
    quote the add-on price line for one add-on. The pull request that
    builds this revision lists each by number with its new text. Items
    that quote the price line quote it for a quote that first became
    complete, which keeps its words. The recorded runs those items
    report stay as records of the code they were made on.

## 13. Open decisions (operator)

- D1. Model for the model adapter and its fallback. **Decided 2026-12-10:**
  the primary model is `claude-haiku-5-5` and the fallback is
  `claude-sonnet-5-5`. Both are configuration; when one is not set, it is the
  model named here. Either can be set only to a model the adapter has request
  settings for (section 7). The first request of a turn
  goes to the primary and the retry to the fallback (section 7). Slice 7
  measures the time from sending a request to the whole result reaching the
  call, for both models, before the live proof; if either model does not fit
  the reply deadline, that comes back to the operator. A fallback slower than
  the deadline would fail every retry, so every failure of the primary would
  end in a hand-off. **Since revision 30** the primary model is sent
  adaptive thinking at low effort. The model is not changed, and the
  fallback's settings are not changed (section 12 item 29).
- D2. Repository name, owner, and license.
- D3. Whether the real demo uses an invented price list or a real detailer's
  menu with permission. **Decided 2026-12-10:** the invented sample price
  list. The opening line's statement that the prices are samples (6.7) stays
  true, so 6.7 is not amended. **Since revision 19** that statement is in
  the text message (6.5), not the opening line, and it stays true there.
- D4. Owner number for hand-off during the judging window, and whether the
  owner is sent the caller's number so a callback can be promised (6.6).
  **Decided 2026-12-11:** the operator's own number, set in configuration; no
  caller number is sent, so 6.6 and 11 are unchanged. **Dropped by
  revision 32**, on the operator's direction of 2026-12-26: this is an
  after-hours call and the agent answers because no human is available,
  so it connects no one to a person. No number is dialed and none is
  configured (6.6). Whether the owner is sent the caller's number belongs
  to the callback request, a later revision.
- D5. Hosting provider for the server. **Decided 2026-12-11:** Render. The
  plan, the service and its settings are created only with the operator's go
  (build sheet section 5).
- D6. The opening line: whether the agent says it is automated and that prices
  are samples (6.7). **Decided 2026-12-10:** it says both. **Amended
  2026-12-16** (revision 19). The operator: "We should start off as if we're
  actually a business", and "I don't want it to just sound like a generic
  demo." The line names the business (Curbside Shine Mobile Detailing, the
  operator's choice), says it is closed right now, and says the agent is its
  automated after-hours assistant. It still says the agent is automated. The
  statement that the prices are samples, and that the business is a demo,
  moves to the text message (6.5).
- D7. The words of revision 34 (6.3, the words of the lines; section
  3). They are what callers hear from the business, so they are the
  operator's: the vehicle question, the price line after a change of
  package, the read-back, "Did you mean ...?", the sample
  `package_question`, and the five sample add-on descriptions. The pull
  request lists every one in one place. **Decided 2026-12-27:** the
  operator saw every line and what differs from his own wording, asked
  for no change, and accepted them with this revision.
