"""The call session: states and transitions of contract sections 6.1, 6.2 and 6.4.

One object per call, changed only by its methods, one event at a time (section
8). It holds no clock and does no input or output: each method returns the
effects the caller must carry out.
"""

from __future__ import annotations

import copy
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, replace
from enum import Enum
from typing import NamedTuple

from phone_quote_agent.menu import Menu
from phone_quote_agent.model_view import (
    AddOnPriceLineSpoken,
    AddOnsOffered,
    CallerSpeech,
    ChangeAcknowledged,
    CurrentQuote,
    FixedLineSpoken,
    MeantAsked,
    ModelReply,
    NameAcknowledged,
    PriceLineSpoken,
    PriceSpoken,
    ProposalName,
    ProposalOutcome,
    QuoteConfirmed,
    QuoteRead,
    Reason,
    RecordedProposal,
    SelectionView,
    ViewEvent,
)
from phone_quote_agent.opening import opening_line
from phone_quote_agent.pricing import QuoteLine, item_price, quote
from phone_quote_agent.quote_form import Outcome, QuoteForm, Selection
from phone_quote_agent.reply_screen import ScreenedReply, screen_reply
from phone_quote_agent.speech import (
    WATCHDOG_BASE_SECONDS,
    WATCHDOG_SECONDS_PER_CHARACTER,
    EndCause,
    SpeechTracker,
    StretchEnded,
    watchdog_seconds,
)
from phone_quote_agent.spoken_lines import (
    add_on_price_line,
    add_on_question,
    all_set_line,
    change_acknowledgement,
    confirmation_line,
    did_you_mean_line,
    package_question,
    price_line,
    price_text,
    read_back_text,
)
from phone_quote_agent.vehicle_name import (
    admit_name,
    name_after,
    read_back_name,
    read_back_says,
)

READ_BACK_FAILURE_LIMIT = 2
MODEL_ATTEMPTS = 2  # the first request and one retry (section 7)
MODEL_HANDOFF_REASONS = frozenset({"caller_asked", "cannot_understand"})
CALLER_ASKED = "caller_asked"


def _model_handoff_reason(value: object) -> str | None:
    if type(value) is str and value in MODEL_HANDOFF_REASONS:
        return value
    return None


class State(Enum):
    COLLECTING = "collecting"
    READ_BACK = "read_back"
    CONFIRMED = "confirmed"
    HANDOFF = "handoff"
    ENDED = "ended"


class SpeechKind(Enum):
    OPENING = "opening"
    READ_BACK = "read_back"
    MODEL_REPLY = "model_reply"
    OFF_MENU = "off_menu"
    OFF_MENU_CHANGED = "off_menu_changed"
    ONE_MOMENT = "one_moment"
    READ_BACK_FAILED = "read_back_failed"
    PRICE = "price"
    ASK_VEHICLE = "ask_vehicle"
    ASK_PACKAGE = "ask_package"
    ASK_ADD_ONS = "ask_add_ons"
    PRICE_LINE = "price_line"
    ADD_ON_PRICE_LINE = "add_on_price_line"
    CHANGE_ACKNOWLEDGED = "change_acknowledged"
    NEUTRAL = "neutral"
    CONFIRMATION = "confirmation"
    CONFIRM_QUESTION = "confirm_question"
    ALL_SET = "all_set"
    NO_ONE_AVAILABLE = "no_one_available"
    CANNOT_HELP = "cannot_help"
    DID_YOU_MEAN = "did_you_mean"


# Speech the model view records as its own event: the model's reply, a price
# answer, the read-back, the confirmation line, the price line, the add-on
# question, the add-on price line, the acknowledgement of a change and the
# `did_you_mean` line. Every other kind is a fixed line, recorded by its kind
# alone and given a note (6.3).
OWN_EVENT_KINDS = frozenset(
    {
        SpeechKind.MODEL_REPLY,
        SpeechKind.PRICE,
        SpeechKind.READ_BACK,
        SpeechKind.CONFIRMATION,
        SpeechKind.ASK_ADD_ONS,
        SpeechKind.PRICE_LINE,
        SpeechKind.ADD_ON_PRICE_LINE,
        SpeechKind.CHANGE_ACKNOWLEDGED,
        SpeechKind.DID_YOU_MEAN,
    }
)


class AddOnOffer(Enum):
    """6.1's `add_on_offer`: the add-on question is asked once, when the quote
    first becomes complete, and the read-back waits until it is settled."""

    OPEN = "open"
    ASKED = "asked"
    SETTLED = "settled"


class Queued(NamedTuple):
    """One piece of speech waiting to be sent: what it is, its text, and the
    model view event recorded when it is sent (None: the fixed line's own
    marker). `holds`: it is a reply of the model's that asks the caller
    something, or a `did_you_mean` line, with nothing left to collect, so
    sending it starts a hold (6.3, "Held"). The mark travels with the
    speech: one dropped from the queue holds nothing, and each of two that
    wait holds when it is sent.
    An add-on price line waits without its text: like the price line and the
    read-back, it states the quote as it is when sent, not when queued."""

    kind: SpeechKind
    text: str
    event: ViewEvent | None
    holds: bool = False
    # An add-on price line said again after a yes sent as `confirm`: it is
    # spoken without the add-on's description, which they have just heard.
    again: bool = False


# What the model can propose (6.4). `set_sms_consent` arrives with the slice
# that owns it and is rejected as unknown until then.
@dataclass(frozen=True, slots=True)
class SetVehicleClass:
    id: object
    # The year, make and model as the caller said them (6.3, revision 34).
    spoken_name: object = None


@dataclass(frozen=True, slots=True)
class SetPackage:
    id: object


@dataclass(frozen=True, slots=True)
class SayPrice:
    item: object


@dataclass(frozen=True, slots=True)
class DidYouMean:
    item: object


@dataclass(frozen=True, slots=True)
class AddAddOn:
    id: object


@dataclass(frozen=True, slots=True)
class RemoveAddOn:
    id: object


@dataclass(frozen=True, slots=True)
class Confirm:
    version: object


@dataclass(frozen=True, slots=True)
class DeclineOffMenu:
    pass


@dataclass(frozen=True, slots=True)
class RequestHandoff:
    reason: object


# Effects.
@dataclass(frozen=True, slots=True)
class Say:
    stretch_id: int
    kind: SpeechKind
    text: str


@dataclass(frozen=True, slots=True)
class SetWatchdog:
    stretch_id: int
    seconds: float


@dataclass(frozen=True, slots=True)
class RequestModel:
    turn: int
    attempt: int
    caller_text: str


@dataclass(frozen=True, slots=True)
class SetReplyDeadline:
    turn: int
    attempt: int
    seconds: float


@dataclass(frozen=True, slots=True)
class ProposalResult:
    turn: int
    index: int
    accepted: bool
    reason: Reason


@dataclass(frozen=True, slots=True)
class EndCall:
    handoff_reason: str


Effect = Say | SetWatchdog | RequestModel | SetReplyDeadline | ProposalResult | EndCall


@dataclass(frozen=True, slots=True)
class Snapshot:
    call_sid: str
    version: int
    selection: Selection
    lines: tuple[QuoteLine, ...]
    total_cents: int
    menu_version: str


@dataclass(frozen=True, slots=True)
class Lines:
    """The fixed wording the session speaks. Templates belong to the money channel.
    The opening line is not here: it is fixed text, not configuration (6.7)."""

    off_menu: str  # 6.4, first form: the response changed nothing in the quote
    off_menu_changed: str  # 6.4, second form: the response also changed the quote
    read_back_failed: str  # the trouble line: closes the call when it cannot go on
    cannot_help: str  # closes the call for `cannot_understand` (6.6)
    no_one_available: str  # answers a caller who asks for a person (6.6)
    confirm_question: str  # a response with nothing to speak in READ_BACK (6.3)
    one_moment: str
    ask_vehicle: str  # spoken for a price question when no vehicle is chosen
    neutral: str  # spoken once when the backstop held back model reply text


@dataclass(frozen=True, slots=True)
class Timing:
    """Configuration for the session's deferred events. The reply deadline has
    no default: the contract does not set one, so the deployment must."""

    reply_deadline_seconds: float
    watchdog_base_seconds: float = WATCHDOG_BASE_SECONDS
    watchdog_seconds_per_character: float = WATCHDOG_SECONDS_PER_CHARACTER


def _recorded_as(kind: SpeechKind) -> str:
    return "its own event" if kind in OWN_EVENT_KINDS else "a fixed-line marker"


@dataclass(frozen=True, slots=True)
class _Plan:
    """What a response will do, read before any of it is applied, so that the
    order of its proposals does not matter (6.3, "Two proposals in one
    response"). `vehicle_class`: the class the response leaves, and
    `vehicle_name` the caller's name for it that it leaves. `held_back`:
    the indexes of its `add_add_on` proposals that are held back. `asked`:
    the add-ons of the add-on price line it causes, each once, in the order
    of their proposals; empty when it causes none. `repeats`: it says the
    unanswered add-on price line again, because it is a yes sent as
    `confirm`. `meant_at`: the index of its `did_you_mean` that stands, the
    first one that names a package or an add-on. `meant`: the item that one
    names, when its line is spoken (6.3, "With other proposals of the same
    response"). `settled`: the add-ons it adds or removes."""

    vehicle_class: str | None
    vehicle_name: str | None
    held_back: frozenset[int]
    asked: tuple[str, ...]
    repeats: bool
    meant_at: int | None
    meant: str | None
    settled: frozenset[str]


class PriceLine(Enum):
    """6.1's `price_line` (revision 33): the price of the complete quote is
    said, and the caller answers, before any add-on is offered."""

    OPEN = "open"
    ASKED = "asked"
    SETTLED = "settled"


class CallSession:
    def __init__(self, call_sid: str, menu: Menu, lines: Lines, timing: Timing) -> None:
        self._call_sid = call_sid
        self._menu = menu
        self._menu_ids = menu.vehicle_class_ids() | menu.package_ids() | menu.add_on_ids()
        self._lines = lines
        self._package_question = package_question(
            menu.package_question, [item.label for item in menu.packages]
        )
        self._all_set = all_set_line(menu.business_name)
        self._timing = timing
        self._form = QuoteForm(menu)
        opening = opening_line(menu.business_name)
        self._speech = SpeechTracker(opening)
        self._kinds: dict[int, tuple[SpeechKind, int | None]] = {
            self._speech.opening_stretch_id: (SpeechKind.OPENING, None)
        }
        self._queue: deque[Queued] = deque()
        # The model view (6.3). The opening line is sent as the call connects.
        self.view: list[ViewEvent] = [FixedLineSpoken(SpeechKind.OPENING.value)]
        self._effects: list[Effect] = [
            SetWatchdog(self._speech.opening_stretch_id, self._watchdog_seconds(opening))
        ]
        self.state = State.COLLECTING
        self.state_version: int | None = None
        self.pending_read_back: int | None = None
        self.add_on_offer = AddOnOffer.OPEN
        # 6.3, "A yes to another question" (revision 33). `quote_asked`: the
        # last question the caller heard is the quote's own, the read-back's
        # or the confirm question. `held`: a reply of the model's has asked
        # them something, and they have not answered it yet.
        self.quote_asked = False
        self.held = False
        self._held_since_turn = 0
        self._held_at_response = False
        self._asked_at_response = False
        self.price_line = PriceLine.OPEN
        # The package the last price line sent in this call named, or None:
        # a price line for another package opens "Sure, we can do" (6.3).
        self._price_line_package: str | None = None
        # 6.3, the add-on price line (revision 33). `priced`: the add-ons
        # whose price, for the vehicle class the quote holds, has been sent.
        # `add_on_price_question`: the add-ons of an add-on price line the
        # caller has not answered yet.
        self.priced: set[str] = set()
        # 6.3, the caller's name for the vehicle (revision 34): words they
        # said in this call, admitted by `admit_name`. It lives as long as
        # the call and is in no snapshot.
        self.vehicle_name: str | None = None
        self._name_used: bool | None = None
        self.add_on_price_question: tuple[str, ...] = ()
        self._question_since_turn = 0
        self._question_repeated = False
        self._question_at_response = False
        self._waits_at_response = False
        # 6.3, "After a wait that was abandoned": the wait for the turn that
        # answered a hold or the add-on price question ended with no result,
        # and no response has been applied since.
        self._answer_abandoned = False
        self.turn = 0
        self.snapshots: dict[int, Snapshot] = {}
        self.handoff_reason: str | None = None
        # Counts the speech ends a yes must come after (6.2 rule 5): each
        # promotion, so "after the speech end of the read-back of v" can be
        # told apart from an earlier read-back of the same version, and each
        # speech end at which `quote_asked` went from false to true.
        self._promotion = 0
        self._utterance_mark: int | None = None
        self._turn_mark = -1
        self._utterance_open = False
        self._awaiting_model = False
        self._attempt = 0
        self._turn_text = ""
        self._spoke_since_promotion = False
        self._failed_version: int | None = None
        self._failed_count = 0
        self._end_sent = False

    @property
    def call_sid(self) -> str:
        return self._call_sid

    @property
    def version(self) -> int:
        return self._form.version

    @property
    def selection(self) -> Selection:
        return self._form.selection

    def start(self) -> list[Effect]:
        """Effects owed at connection: the opening line's watchdog."""
        return self._drain()

    # Messages from Conversation Relay.

    def on_client_speaking_on(self) -> list[Effect]:
        if self._live():
            self._mark_caller_activity()
        return self._drain()

    def on_dtmf(self) -> list[Effect]:
        if self._live():
            self._mark_caller_activity()
        return self._drain()

    def on_prompt(self, text: str, *, last: bool) -> list[Effect]:
        if not self._live():
            return self._drain()
        self._mark_caller_activity()
        if not last:
            self._utterance_open = True
            return self._drain()
        self.turn += 1
        assert self._utterance_mark is not None  # marked just above
        self._turn_mark = self._utterance_mark
        self._utterance_mark = None
        self._utterance_open = False
        self._turn_text = text
        self._attempt = 0
        # The current quote, just before the caller's words (6.3). The request
        # is made from this view at once, and only its response can change
        # the selection.
        self.view.append(
            CurrentQuote(self._selection_view(self._form.selection), self.vehicle_name)
        )
        self.view.append(CallerSpeech(self.turn, text))
        self._request_model()
        return self._drain()

    def on_interrupt(self) -> list[Effect]:
        if self.state is State.ENDED:
            return self._drain()
        if self.state is State.HANDOFF:
            # The caller talked over the hand-off line: it has ended, and the
            # call is passed on. Nothing else changes.
            ended = self._speech.interrupt()
            if ended is not None:
                self._stretch_ended(ended)
                self._pump()
            return self._drain()
        self._mark_caller_activity()
        if self._awaiting_model:
            # The interrupt abandons the request: its wait has ended (6.2 rule 2).
            self._wait_ended()
        self.turn += 1
        self._awaiting_model = False
        self._utterance_open = True
        self._queue.clear()
        ended = self._speech.interrupt()
        if ended is not None:
            self._stretch_ended(ended)
        elif self.state is State.READ_BACK and not self._spoke_since_promotion:
            # Rule 4, second paragraph: it refers to the read-back just heard.
            self._to_collecting()
        self._pump()
        return self._drain()

    def on_tokens_played(self, value: str) -> list[Effect]:
        return self._after_speech_event(self._speech.tokens_played(value))

    def on_agent_speaking_off(self) -> list[Effect]:
        return self._after_speech_event(self._speech.agent_speaking_off())

    def on_watchdog(self, stretch_id: int) -> list[Effect]:
        return self._after_speech_event(self._speech.watchdog(stretch_id))

    def on_closed(self) -> list[Effect]:
        self.state = State.ENDED
        self.state_version = None
        self.pending_read_back = None
        self.quote_asked = False
        self._queue.clear()
        self._effects.clear()
        return []

    # The model.

    def on_model_result(
        self,
        turn: int,
        attempt: int,
        proposals: Sequence[object],
        reply_text: str | None = None,
    ) -> list[Effect]:
        """Apply one model response. A result for an older turn, or for a request
        that has already failed or been answered, is discarded whole."""
        if not self._is_awaited(turn, attempt):
            return self._drain()
        self._awaiting_model = False
        version_before = self._form.version
        name_before = self.vehicle_name
        # 6.2 rule 5 reads both as the response begins to be applied: the
        # response that ends a hold is the answer to the model's question.
        self._held_at_response = self.held
        self._asked_at_response = self.quote_asked
        self._question_at_response = bool(self.add_on_price_question)
        # The first response applied after a wait that was abandoned counts
        # as the one that ended the hold or emptied the question.
        hold_ended = self._end_hold() or self._answer_abandoned
        self._answer_abandoned = False
        answers_question = self._question_answered()
        lines: list[Queued] = []
        accepted: list[RecordedProposal] = []
        confirm_rejected = False
        another_question = False
        # 6.2 rule 2: whether the selection was complete is read before the
        # response, so it does not depend on the order of its proposals.
        complete_before = self._form.selection.is_complete
        plan = self._plan(proposals, complete_before)
        carried = self._settle_waiting_line(plan)
        if plan.vehicle_class != self._form.selection.vehicle_class:
            # Every amount changes with the vehicle class: before any
            # proposal of the response is tested, wherever the change stands.
            # An add-on price line still waiting is sent with the new class's
            # amounts (`_pump`), and asks its question again then.
            self.priced.clear()
            self.add_on_price_question = ()
        repriced = False
        for index, proposal in enumerate(proposals):
            # Recorded against the state this proposal is applied to, after the
            # ones before it in the response.
            recorded = self._recorded(proposal)
            self._name_used = None
            was_accepted, reason = self._apply(proposal, lines, index, plan)
            self._effects.append(ProposalResult(turn, index, was_accepted, reason))
            self.view.append(
                ProposalOutcome(turn, index, recorded, was_accepted, reason, self._name_used)
            )
            if was_accepted:
                accepted.append(recorded)
                if reason is Reason.CHANGED and recorded.name in (
                    ProposalName.SET_VEHICLE_CLASS,
                    ProposalName.SET_PACKAGE,
                ):
                    repriced = True
            elif recorded.name is ProposalName.CONFIRM:
                confirm_rejected = True
                another_question = another_question or reason is Reason.ANOTHER_QUESTION
        accepted_names = [recorded.name for recorded in accepted]
        changed = self._form.version != version_before
        # 6.3, "A change of the name alone": no version changes, because the
        # price and the snapshot would be the same.
        renamed = not changed and self.vehicle_name != name_before
        # 6.3, the confirmation line: a confirm of this response was accepted
        # and no later proposal of it cancelled the confirmation.
        confirmed = next(
            (
                recorded.argument
                for recorded in accepted
                if recorded.name is ProposalName.CONFIRM
                and self.state is State.CONFIRMED
                and recorded.argument == self.state_version
            ),
            None,
        )
        # 6.6: a caller who asked for a person was answered by the call
        # session's own line, so the reply text is not spoken.
        asked_for_person = any(kind is SpeechKind.NO_ONE_AVAILABLE for kind, *_ in lines)
        if changed:
            # 6.4: the response decides the form of the off-menu line, not the
            # decline, so a change applied after the decline counts too. The
            # second form does not say the quote is unchanged.
            second_form: Queued = Queued(
                SpeechKind.OFF_MENU_CHANGED, self._lines.off_menu_changed, None
            )
            lines = [second_form if line.kind is SpeechKind.OFF_MENU else line for line in lines]
        # The caller has answered whichever line was asked: every model
        # result settles it (6.2 rule 2).
        self._caller_answered()
        if complete_before and (
            plan.held_back
            or ProposalName.ADD_ADD_ON in accepted_names
            or any(
                recorded.name is ProposalName.SAY_PRICE
                and recorded.argument in self._menu.add_on_ids()
                for recorded in accepted
            )
        ):
            # The caller has shown which add-on they want, so they are not
            # asked the add-on question; the read-back still lets them change.
            self.add_on_offer = AddOnOffer.SETTLED
        if repriced and self.add_on_offer is AddOnOffer.OPEN:
            # They hear the price of what the quote now holds before any
            # add-on is offered. Once the offer is asked or settled nothing
            # reopens the price line: the read-back says the amounts.
            self.price_line = PriceLine.OPEN
        if self.state is not State.HANDOFF:
            # Order of speech from one response (6.3): reply text, the neutral
            # line if the backstop held anything back, the proposals' lines, then
            # the next question if the spoken reply text asks nothing. Two
            # responses speak no reply text, and it is not screened or recorded:
            # one whose only accepted proposal is decline_off_menu, which answers
            # with the off-menu line alone, and one that changed the quote
            # (revisions 24, 25 and 29). A change that leaves the selection
            # complete is acknowledged by the price line or the read-back,
            # which comes next. One that leaves it incomplete is acknowledged
            # here, first, in a sentence built from the selection alone. Since
            # revision 32 two more speak none: the response that confirms,
            # which the confirmation line answers, and one in which the caller
            # asked for a person. Since revision 33 three more: one whose
            # `confirm` was a yes to another question, one whose `confirm`
            # was rejected after a read-back, for any reason, and one that
            # causes the add-on price line. Each reply may say that something
            # was confirmed or added (6.3).
            queued_before = len(self._queue)
            # "The reply beside any rejected `confirm`" (revision 34): in
            # every state, while the selection is complete.
            unconfirmed = another_question or (
                confirm_rejected and self._form.selection.is_complete
            )
            declined_only = bool(accepted_names) and all(
                name is ProposalName.DECLINE_OFF_MENU for name in accepted_names
            )
            # 6.3, "Did you mean a full detail?": the item its line names,
            # when the line is spoken. It is the last speech of the response.
            meant = plan.meant
            screened = ScreenedReply("", held_back=False, asks=False)
            if not (
                declined_only
                or changed
                or renamed
                or asked_for_person
                or confirmed is not None
                or unconfirmed
                or plan.asked
                or meant is not None
            ):
                screened = screen_reply(reply_text or "")
            # 6.3, "How it is answered". The add-on price line of this
            # response, or the unanswered one again, or none.
            line_add_ons = plan.asked
            question_emptied = False
            if plan.repeats:
                # A yes sent as `confirm`: they hear the line again, once,
                # and the question stays unanswered.
                self._question_repeated = True
                line_add_ons = self.add_on_price_question
            elif (
                not line_add_ons
                and answers_question
                and self.add_on_price_question
                and not (screened.asks or meant is not None)
            ):
                # A reply that asks, or a `did_you_mean` line, leaves it:
                # their next yes is still an answer about the add-on.
                self.add_on_price_question = ()
                question_emptied = True
            if line_add_ons:
                # 6.3, "A line that waits": the line that waited was taken
                # out, and this one names its add-ons first, each once.
                line_add_ons = tuple(dict.fromkeys((*carried, *line_add_ons)))
            # 6.3, "Held": a spoken reply that asks, or a `did_you_mean`
            # line, with nothing left to collect, holds what 6.2 rule 2 makes
            # due until they answer it.
            nothing_to_collect = (
                self.state is not State.COLLECTING or self._form.selection.is_complete
            )
            will_hold = screened.asks and nothing_to_collect
            if changed and (not self._form.selection.is_complete or meant is not None):
                # Beside a `did_you_mean` line a complete quote is
                # acknowledged here too: that line holds the price line and
                # the read-back, so without this the change would not be
                # heard.
                held = self._selection_view(self._form.selection)
                sentence = change_acknowledgement(
                    None
                    if held.vehicle_class is None
                    else self._spoken_vehicle(held.vehicle_class, self.vehicle_name),
                    None if held.package is None else self._menu.label(held.package),
                    [self._menu.label(item_id) for item_id in held.add_ons],
                    beside_did_you_mean=meant is not None,
                )
                self._queue.append(
                    Queued(SpeechKind.CHANGE_ACKNOWLEDGED, sentence, ChangeAcknowledged(held))
                )
            if screened.text:
                self._queue.append(
                    Queued(
                        SpeechKind.MODEL_REPLY,
                        screened.text,
                        ModelReply(turn, screened.text),
                        holds=will_hold,
                    )
                )
            if screened.held_back:
                self._queue.append(Queued(SpeechKind.NEUTRAL, self._lines.neutral, None))
            self._queue.extend(lines)
            if not screened.asks and meant is None:
                # The `did_you_mean` line takes the next question's place.
                self._ask_next_question(lines)
            if isinstance(confirmed, int):
                # Last of its response: it ends with a question, and the caller
                # answers what they heard last. Its amount is the snapshot's.
                self._queue.append(
                    Queued(
                        SpeechKind.CONFIRMATION,
                        confirmation_line(self.snapshots[confirmed].total_cents),
                        QuoteConfirmed(confirmed),
                    )
                )
            if line_add_ons:
                # The last speech of its response.
                self._queue.append(
                    Queued(
                        SpeechKind.ADD_ON_PRICE_LINE,
                        "",
                        AddOnPriceLineSpoken(line_add_ons),
                        # A repeat that takes in a waiting line's add-ons
                        # keeps its mark. With any add-on beyond the
                        # unanswered question it names several and describes
                        # none; with one, that one is the question's own,
                        # whose description they heard.
                        again=plan.repeats,
                    )
                )
            if meant is not None:
                # After every other line of its response. It is a question
                # that is not the quote's.
                self._queue.append(
                    Queued(
                        SpeechKind.DID_YOU_MEAN,
                        did_you_mean_line(
                            self._menu.label(meant), package=meant in self._menu.package_ids()
                        ),
                        MeantAsked(meant),
                        holds=nothing_to_collect,
                    )
                )
            if renamed:
                assert self.vehicle_name is not None
                due = self._quote_line_due() if len(self._queue) == queued_before else None
                # The price line says the name, and the read-back says some
                # names whole. Either acknowledges the name when it is the
                # next speech of this response and says it. Otherwise it is
                # acknowledged first, and a read-back that is due follows.
                renamed = not (
                    due is SpeechKind.PRICE_LINE
                    or (due is SpeechKind.READ_BACK and read_back_says(self.vehicle_name))
                )
            if renamed:
                assert self.vehicle_name is not None
                self._queue.insert(
                    queued_before,
                    Queued(
                        SpeechKind.CHANGE_ACKNOWLEDGED,
                        change_acknowledgement(self.vehicle_name, None, []),
                        # A marker of its own: the sentence said nothing of
                        # what the quote holds, and the quote may be complete.
                        NameAcknowledged(),
                    ),
                )
            silent = len(self._queue) == queued_before
            if self.state is State.READ_BACK:
                # 6.3, "The quote is asked about again": the confirm question
                # is the last speech of a response that leaves another
                # question, or none, as the last one they heard. A reply that
                # asks holds instead, and so does one still unanswered or
                # still waiting to be sent: the result of a turn that began
                # before it was sent puts no second question on top of it.
                holding = self.held or self._question_waits()
                if not holding and (confirm_rejected or silent or renamed or not self.quote_asked):
                    self._queue.append(
                        Queued(SpeechKind.CONFIRM_QUESTION, self._lines.confirm_question, None)
                    )
            elif (
                self.state is State.CONFIRMED
                and confirmed is None
                and not line_add_ons
                and meant is None
                # 6.3, "An older turn's result": no closing line is put on
                # top of a question that stands or still waits to be sent.
                and not (self.held or self.add_on_price_question or self._question_waits())
            ):
                if another_question or ((hold_ended or question_emptied) and silent):
                    # After a yes to another question "you're all set" would
                    # sound as if it had been added: they hear what is
                    # confirmed, from the snapshot (6.3).
                    version = self.state_version
                    assert version is not None  # CONFIRMED keeps the version read
                    self._queue.append(
                        Queued(
                            SpeechKind.CONFIRMATION,
                            confirmation_line(self.snapshots[version].total_cents),
                            QuoteConfirmed(version),
                        )
                    )
                elif silent:
                    self._queue.append(Queued(SpeechKind.ALL_SET, self._all_set, None))
        self._pump()
        return self._drain()

    def _question_waits(self) -> bool:
        """Speech that will put a question of its own to the caller still
        waits to be sent: a reply that will hold, a `did_you_mean` line or an
        add-on price line."""
        return any(item.holds or item.kind is SpeechKind.ADD_ON_PRICE_LINE for item in self._queue)

    def _settle_waiting_line(self, plan: _Plan) -> tuple[str, ...]:
        """6.3, "A line that waits", before the response is applied. An add-on
        the response adds or removes is taken out of a waiting add-on price
        line, and the line is dropped when none is left. When the response
        causes a line of its own the waiting one is taken out, so two never
        wait together; its add-ons are returned for the new line to name
        first. Then `_waits_at_response` is read: a response that dropped
        the line is treated as if none had waited."""
        carried: tuple[str, ...] = ()
        for at, item in enumerate(self._queue):
            if isinstance(item.event, AddOnPriceLineSpoken):
                kept = tuple(a for a in item.event.add_ons if a not in plan.settled)
                if not kept or plan.asked or plan.repeats:
                    del self._queue[at]
                    carried = kept
                elif kept != item.event.add_ons:
                    # A repeat that loses an add-on is no longer the line
                    # they heard. Left with one add-on, it describes it:
                    # a line for several described none.
                    self._queue[at] = item._replace(event=AddOnPriceLineSpoken(kept), again=False)
                break
        self._waits_at_response = self._question_waits()
        return carried

    def _plan(self, proposals: Sequence[object], complete_before: bool) -> _Plan:
        """Read a response before it is applied, on a copy of the quote form.
        Nothing here changes the call."""
        applied: list[tuple[int, object]] = []
        for index, proposal in enumerate(proposals):
            applied.append((index, proposal))
            if (
                isinstance(proposal, RequestHandoff)
                and _model_handoff_reason(proposal.reason) is not None
                and proposal.reason != CALLER_ASKED
            ):
                break  # nothing after a hand-off is applied
        before = self._form.selection
        form = copy.copy(self._form)
        vehicle_name = self.vehicle_name
        for _, proposal in applied:
            if isinstance(proposal, SetVehicleClass):
                outcome = form.set_vehicle_class(proposal.id)
                if outcome is not Outcome.REJECTED:
                    _, vehicle_name = self._name_after(vehicle_name, proposal.spoken_name, outcome)
        vehicle_class = form.selection.vehicle_class
        priced = self.priced if vehicle_class == before.vehicle_class else set()
        add_on_ids = self._menu.add_on_ids()
        form = copy.copy(self._form)
        held_back: set[int] = set()
        asked: list[tuple[str, bool]] = []  # the add-on, and whether an add was held back
        # What an accepted proposal of the response settles: a package was
        # chosen, or an add-on was added or removed.
        settled: set[object] = set()
        package_chosen = False
        meant_at: tuple[int, str] | None = None
        handed_off = False
        for index, proposal in applied:
            match proposal:
                case SetVehicleClass(id=item_id):
                    form.set_vehicle_class(item_id)
                case SetPackage(id=item_id):
                    if form.set_package(item_id) is not Outcome.REJECTED:
                        package_chosen = True
                case RemoveAddOn(id=item_id):
                    if form.remove_add_on(item_id) is not Outcome.REJECTED:
                        settled.add(item_id)
                case AddAddOn(id=item_id):
                    if (
                        complete_before
                        and type(item_id) is str
                        and item_id in add_on_ids
                        and item_id not in form.selection.add_ons
                        and item_id not in priced
                    ):
                        held_back.add(index)
                        asked.append((item_id, True))
                    elif form.add_add_on(item_id) is not Outcome.REJECTED:
                        settled.add(item_id)
                case SayPrice(item=item) if (
                    complete_before and type(item) is str and item in add_on_ids
                ):
                    asked.append((item, False))
                case DidYouMean(item=item) if meant_at is None and self._can_be_meant(item):
                    assert isinstance(item, str)
                    meant_at = (index, item)
                case RequestHandoff(reason=reason) if reason != CALLER_ASKED:
                    # The last of `applied`: the one that hands the call off.
                    handed_off = _model_handoff_reason(reason) is not None
        after = form.selection
        # A price question joins the line only for an add-on the quote holds
        # neither before the response nor once its changes are applied.
        named = [
            item_id
            for item_id, was_held_back in asked
            if was_held_back or (item_id not in before.add_ons and item_id not in after.add_ons)
        ]
        # 6.3, "A yes to another question": while the add-on price line is
        # unanswered every `confirm` is a yes to it. The line is said again,
        # once, when the response changes nothing in the quote.
        repeats = (
            not named
            and self._question_answered()
            and not self._question_repeated
            and form.version == self._form.version
            and any(isinstance(proposal, Confirm) for _, proposal in applied)
        )
        meant = None
        if meant_at is not None and not (handed_off or named or repeats):
            _, item = meant_at
            # A response that both acts on the item and asks about it is
            # heard only acting.
            if not (package_chosen if item in self._menu.package_ids() else item in settled):
                meant = item
        return _Plan(
            vehicle_class,
            vehicle_name,
            frozenset(held_back),
            tuple(dict.fromkeys(named)),
            repeats,
            None if meant_at is None else meant_at[0],
            meant,
            frozenset(item for item in settled if isinstance(item, str)),
        )

    def _can_be_meant(self, item: object) -> bool:
        """`did_you_mean` names a package or an add-on, never a vehicle
        class (6.4, revision 34)."""
        return type(item) is str and item in (self._menu.package_ids() | self._menu.add_on_ids())

    def _name_after(
        self, holds: str | None, spoken_name: object, outcome: Outcome
    ) -> tuple[str | None, str | None]:
        """The name as it is admitted, or None, and the name the call holds
        after an accepted `set_vehicle_class`: 6.3's one admission check,
        against the final prompts of this call and, for the class the quote
        already holds, the name the call holds."""
        class_changed = outcome is Outcome.CHANGED
        admitted = None
        if type(spoken_name) is str:
            prompts = [event.text for event in self.view if isinstance(event, CallerSpeech)]
            admitted = admit_name(spoken_name, prompts, held=None if class_changed else holds)
        return admitted, name_after(holds, admitted, class_changed=class_changed)

    def _spoken_vehicle(self, vehicle_class: str, name: str | None) -> str:
        """What stands in "your {...}" outside the read-back (6.3, "Where it
        is spoken")."""
        return name or self._menu.label(vehicle_class)

    def _set_vehicle_class(self, item_id: object, spoken_name: object) -> tuple[bool, Reason]:
        """A name never makes the proposal fail (6.4): the class is set as if
        none had been sent, and the outcome says whether a name was used."""
        outcome = self._form.set_vehicle_class(item_id)
        if outcome is not Outcome.REJECTED:
            admitted, self.vehicle_name = self._name_after(self.vehicle_name, spoken_name, outcome)
            if spoken_name is not None:
                self._name_used = admitted is not None
        return self._changed(outcome)

    def _add_on_price_line(self, add_ons: tuple[str, ...], *, again: bool) -> Queued:
        """The line as it is sent. Every amount is read from the quote now: a
        line that waited behind other speech while a later response changed
        the vehicle class or the package states the changed quote's. For one
        add-on its description opens the line, unless it is said `again`."""
        selection = self._form.selection
        assert selection.vehicle_class is not None  # asked only of a complete quote
        prices = [
            (self._menu.label(item_id), item_price(item_id, selection.vehicle_class, self._menu))
            for item_id in add_ons
        ]
        total = description = None
        if len(add_ons) == 1:
            with_it = replace(selection, add_ons=selection.add_ons | set(add_ons))
            total = quote(with_it, self._menu).total_cents
            if not again:
                description = self._menu.description(add_ons[0])
        return Queued(
            SpeechKind.ADD_ON_PRICE_LINE,
            add_on_price_line(prices, total, description),
            AddOnPriceLineSpoken(add_ons),
        )

    def _question_answered(self) -> bool:
        """The wait for a model result has ended, for a turn whose final
        prompt arrived after the unanswered add-on price line was sent."""
        return bool(self.add_on_price_question) and self.turn > self._question_since_turn

    def _ask_next_question(self, lines: Sequence[Queued]) -> None:
        """6.3 "The next question": no spoken reply text of the response asks the
        caller anything, so ask for the first missing part of an incomplete
        quote while collecting. Add-ons are optional: a complete quote gets the
        add-on question once, and then its read-back (6.2 rule 2)."""
        selection = self._form.selection
        if self.state is not State.COLLECTING or selection.is_complete:
            return
        if selection.vehicle_class is not None:
            self._queue.append(Queued(SpeechKind.ASK_PACKAGE, self._package_question, None))
        elif SpeechKind.ASK_VEHICLE not in (kind for kind, *_ in lines):
            # A say_price of this response may already have asked.
            self._queue.append(Queued(SpeechKind.ASK_VEHICLE, self._lines.ask_vehicle, None))

    def on_model_failure(self, turn: int, attempt: int) -> list[Effect]:
        """The model returned nothing usable, errored or refused."""
        return self._model_failed(turn, attempt)

    def on_reply_deadline(self, turn: int, attempt: int) -> list[Effect]:
        """The reply deadline set for this request has passed."""
        return self._model_failed(turn, attempt)

    def _model_failed(self, turn: int, attempt: int) -> list[Effect]:
        if not self._is_awaited(turn, attempt):
            return self._drain()
        if attempt < MODEL_ATTEMPTS:
            self._queue.append(Queued(SpeechKind.ONE_MOMENT, self._lines.one_moment, None))
            self._request_model()
        else:
            # The model-failure row ends the wait for this turn (6.2 rule 2).
            self._wait_ended()
            # The line owed for attempt 1 may still be waiting behind earlier
            # speech. The caller hears it before the hand-off (section 7).
            owed = SpeechKind.ONE_MOMENT in (kind for kind, *_ in self._queue)
            self._hand_off("agent_unavailable", self._trouble_line())
            if owed:
                self._queue.appendleft(Queued(SpeechKind.ONE_MOMENT, self._lines.one_moment, None))
        self._pump()
        return self._drain()

    def _is_awaited(self, turn: int, attempt: int) -> bool:
        """Every deferred model event is checked against the request it was for."""
        return (
            self._live() and self._awaiting_model and turn == self.turn and attempt == self._attempt
        )

    def _request_model(self) -> None:
        self._awaiting_model = True
        self._attempt += 1
        self._effects.append(RequestModel(self.turn, self._attempt, self._turn_text))
        self._effects.append(
            SetReplyDeadline(self.turn, self._attempt, self._timing.reply_deadline_seconds)
        )

    def _watchdog_seconds(self, text: str) -> float:
        return watchdog_seconds(
            text, self._timing.watchdog_base_seconds, self._timing.watchdog_seconds_per_character
        )

    def _apply(
        self, proposal: object, lines: list[Queued], index: int, plan: _Plan
    ) -> tuple[bool, Reason]:
        if self.state is State.HANDOFF:
            return False, Reason.HANDING_OFF
        match proposal:
            case SetVehicleClass(id=item_id, spoken_name=spoken_name):
                return self._set_vehicle_class(item_id, spoken_name)
            case SetPackage(id=item_id):
                return self._changed(self._form.set_package(item_id))
            case AddAddOn(id=item_id):
                if index in plan.held_back:
                    # 6.3: they hear its price before it is added.
                    return False, Reason.PRICE_TOLD_FIRST
                return self._changed(self._form.add_add_on(item_id))
            case RemoveAddOn(id=item_id):
                return self._changed(self._form.remove_add_on(item_id))
            case Confirm(version=version):
                return self._confirm(version, plan)
            case DeclineOffMenu():
                lines.append(Queued(SpeechKind.OFF_MENU, self._lines.off_menu, None))
                return True, Reason.OFF_MENU_LINE
            case SayPrice(item=item):
                return self._say_price(item, lines, plan)
            case DidYouMean(item=item):
                # The plan decides whether the line is spoken, so that the
                # order of the response's proposals does not matter.
                if not self._can_be_meant(item):
                    return False, Reason.NOT_PRICED_ITEM
                if index != plan.meant_at:
                    return False, Reason.SECOND_DID_YOU_MEAN
                if plan.meant is None:
                    return False, Reason.MEANT_NOT_ASKED
                return True, Reason.MEANT_ASKED
            case RequestHandoff(reason=reason):
                if type(reason) is not str or reason not in MODEL_HANDOFF_REASONS:
                    return False, Reason.UNKNOWN_HANDOFF_REASON
                if reason == CALLER_ASKED:
                    # 6.6: no one is available, and the call goes on. No state
                    # changes. The line is spoken once for a response.
                    if SpeechKind.NO_ONE_AVAILABLE not in (kind for kind, *_ in lines):
                        lines.append(
                            Queued(SpeechKind.NO_ONE_AVAILABLE, self._lines.no_one_available, None)
                        )
                    return True, Reason.NO_ONE_AVAILABLE
                self._hand_off(
                    reason, Queued(SpeechKind.CANNOT_HELP, self._lines.cannot_help, None)
                )
                return True, Reason.HANDOFF_STARTED
            case _:
                return False, Reason.UNKNOWN_PROPOSAL

    def _recorded(self, proposal: object) -> RecordedProposal:
        """The proposal as its outcome records it (6.3). An argument outside its
        closed set is recorded as absent, whatever the proposal's fate."""
        match proposal:
            case SetVehicleClass(id=item_id):
                return RecordedProposal(ProposalName.SET_VEHICLE_CLASS, self._menu_id(item_id))
            case SetPackage(id=item_id):
                return RecordedProposal(ProposalName.SET_PACKAGE, self._menu_id(item_id))
            case AddAddOn(id=item_id):
                return RecordedProposal(ProposalName.ADD_ADD_ON, self._menu_id(item_id))
            case RemoveAddOn(id=item_id):
                return RecordedProposal(ProposalName.REMOVE_ADD_ON, self._menu_id(item_id))
            case SayPrice(item=item):
                return RecordedProposal(ProposalName.SAY_PRICE, self._menu_id(item))
            case DidYouMean(item=item):
                return RecordedProposal(ProposalName.DID_YOU_MEAN, self._menu_id(item))
            case Confirm(version=version):
                return RecordedProposal(ProposalName.CONFIRM, self._version_number(version))
            case DeclineOffMenu():
                return RecordedProposal(ProposalName.DECLINE_OFF_MENU, None)
            case RequestHandoff(reason=reason):
                return RecordedProposal(ProposalName.REQUEST_HANDOFF, _model_handoff_reason(reason))
            case _:
                return RecordedProposal(None, None)

    def _menu_id(self, value: object) -> str | None:
        if type(value) is str and value in self._menu_ids:
            return value
        return None

    def _version_number(self, value: object) -> int | None:
        """A version number this call's quote has had: 0 up to the current one."""
        if type(value) is int and 0 <= value <= self._form.version:
            return value
        return None

    def _say_price(self, item: object, lines: list[Queued], plan: _Plan) -> tuple[bool, Reason]:
        """Queue the answer to a price question. Changes nothing else (6.3).
        The amount is for the vehicle class the response leaves, wherever
        the `say_price` stands in it. An add-on the add-on price line names
        gets no separate answer."""
        if type(item) is not str or item not in (
            self._menu.package_ids() | self._menu.add_on_ids()
        ):
            return False, Reason.NOT_PRICED_ITEM
        vehicle_class = plan.vehicle_class
        if vehicle_class is None:
            lines.append(Queued(SpeechKind.ASK_VEHICLE, self._lines.ask_vehicle, None))
            return True, Reason.ASKED_FOR_VEHICLE
        if item in plan.asked:
            return True, Reason.PRICE_ANSWER
        text = price_text(
            self._menu.label(item),
            self._spoken_vehicle(vehicle_class, plan.vehicle_name),
            item_price(item, vehicle_class, self._menu),
        )
        lines.append(Queued(SpeechKind.PRICE, text, PriceSpoken(item, vehicle_class)))
        return True, Reason.PRICE_ANSWER

    def _changed(self, outcome: Outcome) -> tuple[bool, Reason]:
        if outcome is Outcome.REJECTED:
            return False, Reason.NOT_IN_MENU
        if outcome is Outcome.CHANGED:
            self._to_collecting()  # rule 1
            return True, Reason.CHANGED
        return True, Reason.NO_OP

    def _confirm(self, version: object, plan: _Plan) -> tuple[bool, Reason]:
        # 6.3, "No confirmation": given ahead of any other reason of rule 5.
        # A response that causes the add-on price line asks about the add-on,
        # wherever the `confirm` stands in it.
        if (
            self._held_at_response
            or self._question_at_response
            # "An older turn's result": a question that still waits to be
            # sent is the next thing put to them, and this is not its answer.
            or self._waits_at_response
            or plan.asked
            or (self.state is State.READ_BACK and not self._asked_at_response)
        ):
            return False, Reason.ANOTHER_QUESTION
        if plan.meant is not None:
            # 6.2 rule 5 (revision 34): the `did_you_mean` line of this
            # response asks another question after the yes, wherever the
            # `confirm` stands in it.
            return False, Reason.ASKED_ANOTHER_QUESTION
        if self.state is not State.READ_BACK:
            return False, Reason.NOTHING_HEARD
        if type(version) is not int or version != self.state_version:
            return False, Reason.NOT_THE_VERSION_READ
        if version != self._form.version:
            return False, Reason.VERSION_NOT_CURRENT
        if self._turn_mark != self._promotion:
            return False, Reason.CALLER_BEGAN_EARLY
        priced = quote(self._form.selection, self._menu)
        self.snapshots[version] = Snapshot(
            call_sid=self._call_sid,
            version=version,
            selection=self._form.selection,
            lines=priced.lines,
            total_cents=priced.total_cents,
            menu_version=self._menu.menu_version,
        )
        self.state = State.CONFIRMED
        self.quote_asked = False
        return True, Reason.CONFIRMED

    # Internals.

    def _live(self) -> bool:
        return self.state not in (State.HANDOFF, State.ENDED)

    def _mark_caller_activity(self) -> None:
        """Remember when the utterance began, as the number of promotions so far.
        Messages arrive in order, so its first message decides whether all of it
        came after the speech end of the read-back now in READ_BACK."""
        if self._utterance_mark is None:
            self._utterance_mark = self._promotion

    def _to_collecting(self) -> None:
        self.state = State.COLLECTING
        self.state_version = None
        self.pending_read_back = None
        self.quote_asked = False

    def _after_speech_event(self, ended: StretchEnded | None) -> list[Effect]:
        if ended is not None:
            self._stretch_ended(ended)
            self._pump()
        return self._drain()

    def _stretch_ended(self, ended: StretchEnded) -> None:
        kind, version = self._kinds.pop(ended.stretch_id)
        if kind is SpeechKind.CONFIRM_QUESTION:
            # Sent is not heard: only a confirm question played in full puts
            # the quote's question last. One spoken while it already was
            # last does not move the point a yes must come after (rule 5).
            # An interrupted stretch, or one the watchdog closed, is never
            # reported as played in full.
            if ended.played_in_full and self.state is State.READ_BACK and not self.quote_asked:
                self.quote_asked = True
                self._promotion += 1
            return
        if kind is not SpeechKind.READ_BACK or self.pending_read_back != version:
            return
        if ended.cause is EndCause.INTERRUPT:
            self.pending_read_back = None  # rule 3
        elif ended.played_in_full:
            if self.state is State.COLLECTING and version == self._form.version:
                self.state = State.READ_BACK  # rule 4
                self.state_version = version
                self.quote_asked = True
                self._promotion += 1
                self._spoke_since_promotion = False
                self._failed_version, self._failed_count = None, 0
            self.pending_read_back = None
        else:
            assert version is not None  # read-backs always carry their version
            self.pending_read_back = None
            self._read_back_failed(version)

    def _read_back_failed(self, version: int) -> None:
        if self._failed_version != version:
            self._failed_version, self._failed_count = version, 0
        self._failed_count += 1
        if self._failed_count >= READ_BACK_FAILURE_LIMIT and self._live():
            self._hand_off("read_back_failed", self._trouble_line())

    def _trouble_line(self) -> Queued:
        """6.6: the closing line for `read_back_failed` and `agent_unavailable`."""
        return Queued(SpeechKind.READ_BACK_FAILED, self._lines.read_back_failed, None)

    def _hand_off(self, reason: str, closing_line: Queued) -> None:
        """Enter HANDOFF: the agent cannot go on (6.6). Queued speech is
        dropped and the closing line is the one thing still said. The `end`
        message follows its speech end (`_pump`); the call goes to no one."""
        self.state = State.HANDOFF
        self.state_version = None
        self.pending_read_back = None
        self.quote_asked = False
        self.handoff_reason = reason
        self._queue.clear()
        self._queue.append(closing_line)

    def _pump(self) -> None:
        """Send the next speech, if any is due and no stretch is in progress."""
        if self.state is State.ENDED or self._speech.in_progress:
            return
        if self._queue:
            item = self._queue.popleft()
            if isinstance(item.event, AddOnPriceLineSpoken):
                item = self._add_on_price_line(item.event.add_ons, again=item.again)
            self._say(item.kind, item.text, item.event, item.holds)
        elif self.state is State.HANDOFF:
            if not self._end_sent:
                self._end_sent = True
                self._effects.append(EndCall(self.handoff_reason or ""))
        elif (due := self._quote_line_due()) is not None:
            selection = self._form.selection
            assert selection.vehicle_class is not None and selection.package is not None
            vehicle_label = self._menu.label(selection.vehicle_class)
            if due is SpeechKind.PRICE_LINE:
                # Every amount is read from the quote when the line is sent.
                text = price_line(
                    quote(selection, self._menu),
                    self._spoken_vehicle(selection.vehicle_class, self.vehicle_name),
                    package_changed=self._price_line_package not in (None, selection.package),
                )
                held = self._selection_view(selection)
                self._say(SpeechKind.PRICE_LINE, text, PriceLineSpoken(held))
                self.price_line = PriceLine.ASKED
                self._price_line_package = selection.package
                return
            if due is SpeechKind.ASK_ADD_ONS:
                offered = self._add_ons_to_offer()
                question = add_on_question(
                    self._menu.label(selection.package),
                    [self._menu.label(item_id) for item_id in offered],
                    quote(selection, self._menu).total_cents,
                )
                self._say(SpeechKind.ASK_ADD_ONS, question, AddOnsOffered(offered))
                self.add_on_offer = AddOnOffer.ASKED
                return
            if self.add_on_offer is AddOnOffer.OPEN:
                # Nothing to offer. The read-back says every amount and asks,
                # so no price line comes before it.
                self.add_on_offer = AddOnOffer.SETTLED
                self.price_line = PriceLine.SETTLED
            version = self._form.version
            # A read-back must be reported played in full, so it says of the
            # name only what the traces showed reported as sent (6.3).
            in_read_back = read_back_name(self.vehicle_name) if self.vehicle_name else None
            text = read_back_text(quote(selection, self._menu), in_read_back or vehicle_label)
            # The note states the selection the spoken read-back was priced from.
            self._say(
                SpeechKind.READ_BACK, text, QuoteRead(version, self._selection_view(selection))
            )
            self.pending_read_back = version  # rule 2

    def _quote_awaits_read_back(self) -> bool:
        """Every condition of 6.2 rule 2 but the last: the read-back is due when
        these hold and `add_on_offer` is settled, and the add-on question is
        spoken in its place when these hold and the offer is open."""
        return (
            self.state is State.COLLECTING
            and self._form.selection.is_complete
            and self.pending_read_back is None
            and not self._awaiting_model
            and not self._utterance_open
            and not self.held
            and not self.add_on_price_question
        )

    def _quote_line_due(self) -> SpeechKind | None:
        """Which line of the quote is sent next, if any: 6.2 rule 2, "Before
        the first read-back". The price line, the caller's answer, the add-on
        question, the caller's answer, the read-back; each of the first two
        takes the read-back's place. Nothing here changes the call."""
        if not self._quote_awaits_read_back():
            return None
        if self.add_on_offer is AddOnOffer.OPEN and self._add_ons_to_offer():
            if self.price_line is PriceLine.OPEN:
                return SpeechKind.PRICE_LINE
            if self.price_line is PriceLine.SETTLED:
                return SpeechKind.ASK_ADD_ONS
            return None
        if self.add_on_offer is AddOnOffer.ASKED:
            return None
        return SpeechKind.READ_BACK

    def _add_ons_to_offer(self) -> tuple[str, ...]:
        """The add-ons the add-on question would offer (6.2 rule 2): those the
        menu lists for the selection's package that the selection does not
        hold, in that list's order."""
        selection = self._form.selection
        assert selection.package is not None
        return tuple(
            item_id
            for item_id in self._menu.add_on_offers[selection.package]
            if item_id not in selection.add_ons
        )

    def _caller_answered(self) -> None:
        """The wait for a model result has ended (6.2 rule 2). The price line
        and the add-on question are each sent only when no result is due and
        no utterance is open, so while one is asked, every result waited for
        is for a turn that began after it: the caller has answered it."""
        if self.price_line is PriceLine.ASKED:
            self.price_line = PriceLine.SETTLED
        if self.add_on_offer is AddOnOffer.ASKED:
            self.add_on_offer = AddOnOffer.SETTLED

    def _wait_ended(self) -> None:
        """The wait for a model result has ended with no result, by the
        model-failure row or by an interrupt that abandons the request. A
        hold ends and the add-on price question is emptied as a response for
        the turn would have done (6.3), and nothing was spoken for it."""
        self._caller_answered()
        ended = self._end_hold()
        if self._question_answered():
            self.add_on_price_question = ()
            ended = True
        if ended:
            self._answer_abandoned = True

    def _end_hold(self) -> bool:
        """The wait for a model result has ended (6.2 rule 2), for a turn
        whose final prompt arrived after the reply that holds was sent: the
        caller has answered the model's question. True when a hold ended."""
        if self.held and self.turn > self._held_since_turn:
            self.held = False
            return True
        return False

    def _say(
        self, kind: SpeechKind, text: str, event: ViewEvent | None = None, holds: bool = False
    ) -> None:
        # Recorded when sent, not when reported played (6.3). A read-back's
        # version is the one its event records.
        if (event is None) != (kind not in OWN_EVENT_KINDS):
            raise ValueError(f"{kind.value} speech must be recorded as {_recorded_as(kind)}")
        stretch_id = self._speech.begin(text)
        if event is None:
            event = FixedLineSpoken(kind.value)
        version = event.version if isinstance(event, QuoteRead) else None
        if holds:
            # Every token of the reply is sent here. Its question is now the
            # last one put to the caller, not the quote's (6.3).
            self.quote_asked = False
            self.held = True
            self._held_since_turn = self.turn
        self._price_sent(event)
        self.view.append(event)
        self._kinds[stretch_id] = (kind, version)
        self._spoke_since_promotion = True
        self._effects.append(Say(stretch_id, kind, text))
        self._effects.append(SetWatchdog(stretch_id, self._watchdog_seconds(text)))

    def _price_sent(self, event: ViewEvent) -> None:
        """6.3, `priced`: speech that states an add-on's price, for the
        vehicle class the quote holds, is being sent. "Sent" is enough."""
        vehicle_class = self._form.selection.vehicle_class
        match event:
            case PriceSpoken(item=item, vehicle_class=spoken_for):
                if spoken_for == vehicle_class and item in self._menu.add_on_ids():
                    self.priced.add(item)
            case PriceLineSpoken(held=held) | QuoteRead(selection=held):
                # Each is built from the quote in the step that sends it.
                self.priced.update(held.add_ons)
            case AddOnPriceLineSpoken(add_ons=add_ons):
                self.priced.update(add_ons)
                if self.add_on_price_question != add_ons:
                    self._question_repeated = False
                self.add_on_price_question = add_ons
                self._question_since_turn = self.turn
                if self.state is State.READ_BACK:
                    # The quote is asked about again before a yes can confirm
                    # it: after a "no" the read-back of the same version.
                    self._to_collecting()

    def _selection_view(self, selection: Selection) -> SelectionView:
        """A selection of the quote form as the model is shown it: menu ids,
        add-ons in menu order (6.3, "The current quote")."""
        return SelectionView(
            selection.vehicle_class,
            selection.package,
            tuple(item.id for item in self._menu.add_ons if item.id in selection.add_ons),
        )

    def _drain(self) -> list[Effect]:
        effects, self._effects = self._effects, []
        return effects
