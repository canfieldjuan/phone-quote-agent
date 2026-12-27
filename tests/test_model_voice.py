"""Contract section 12 item 17 (a) and (b): the model writes in the voice the
caller hears (6.3, "Whose voice the model writes in").

The model's input names the model as the one who speaks to the caller: the
system prompt says so, and every note that reports speech to the caller says
"you" did it. Nothing in the input names "the agent" as a speaker, because the
model copied that voice into replies the caller would hear.
"""

import json
import re
from pathlib import Path

import pytest

from phone_quote_agent.menu import load_menu
from phone_quote_agent.model_input import render, system_prompt
from phone_quote_agent.model_tools import tool_definitions
from phone_quote_agent.model_view import (
    AddOnsOffered,
    CallerSpeech,
    ChangeAcknowledged,
    CurrentQuote,
    FixedLineSpoken,
    ModelReply,
    PriceLineSpoken,
    PriceSpoken,
    ProposalName,
    ProposalOutcome,
    QuoteConfirmed,
    QuoteRead,
    Reason,
    RecordedProposal,
    SelectionView,
    menu_view,
)
from phone_quote_agent.reply_screen import names_the_caller
from phone_quote_agent.session import OWN_EVENT_KINDS, SpeechKind

MENU_PATH = Path(__file__).resolve().parents[1] / "config" / "menu.json"

# The view records a fixed line by its kind; the read-back, the price answer,
# the add-on question and the model's own reply are recorded as their own events.
FIXED_LINE_KINDS = tuple(kind for kind in SpeechKind if kind not in OWN_EVENT_KINDS)

# A speech note names the model as the one who spoke: "you" is the subject of
# the verb of speaking.
SPEAKER = re.compile(r"\byou (greeted|asked|told|read)\b", re.IGNORECASE)
CURRENT_QUOTE = "(The quote now holds: "


@pytest.fixture
def view():
    return menu_view(load_menu(MENU_PATH))


def speech_events():
    """Every kind of speech to the caller the model's input reports: each fixed
    line, a price answer, the price line, the add-on question, a read-back,
    the confirmation line and the acknowledgement of a change."""
    suv_full = SelectionView("suv", "full", ())
    return [
        *(FixedLineSpoken(kind.value) for kind in FIXED_LINE_KINDS),
        PriceSpoken("clay_wax", "suv"),
        PriceLineSpoken(SelectionView("suv", "full", ("pet_hair",))),
        AddOnsOffered(("clay_wax", "odor_treatment")),
        QuoteRead(2, suv_full),
        QuoteConfirmed(2),
        ChangeAcknowledged(SelectionView("suv", None, ("pet_hair",))),
    ]


def rendered_texts(view):
    events = [
        *speech_events(),
        CurrentQuote(SelectionView("suv", "full", ())),
        CallerSpeech(1, "Okay."),
    ]
    [message] = render(events, view)
    return [block["text"] for block in message["content"] if block["type"] == "text"]


def test_the_system_prompt_says_the_model_is_the_voice_the_caller_hears(view):
    # 17 (a)
    prompt = system_prompt(view)
    flat = " ".join(prompt.split())
    assert "You are the voice they hear: what you write is said to them as your own words." in flat
    assert (
        'Speak to them as "you" and of yourself as "I", and never speak of them in the '
        "third person."
    ) in flat
    assert "Never describe them, the call or the quote the way a note does." in flat
    # A price answer and the read-back are said for the model.
    assert (
        "call say_price, and the price is said for you, in your voice, right after your reply."
    ) in flat
    assert "Prices and the read-back are said for you when they are due." in flat
    assert "Lines in parentheses are notes about what you said to them" in flat


def test_every_speech_note_names_the_model_as_the_speaker(view):
    # 17 (b)
    notes = [
        text
        for text in rendered_texts(view)
        if text.startswith("(") and not text.startswith(CURRENT_QUOTE)
    ]
    assert len(notes) == len(speech_events())
    for note in notes:
        assert SPEAKER.search(note), note


def test_no_note_tool_or_system_prompt_names_the_agent(view):
    # 17 (b)
    texts = [
        *rendered_texts(view),
        system_prompt(view),
        json.dumps(tool_definitions(view)),
    ]
    for text in texts:
        assert "the agent" not in text.lower(), text


def test_no_text_the_model_reads_offers_a_person(view):
    """6.6, part B of revision 32 (item 31 (h)): the notes, the tool
    descriptions and the system prompt say what 6.6 says. No person can be
    reached, the model offers none, and nothing says the call is handed to
    one."""
    tools = {t["name"]: t["description"] for t in tool_definitions(view)}
    assert tools["request_handoff"] == (
        "No person can be reached on this call, and you offer none. caller_asked: they "
        "asked for a person; they are told that no one is available and that you can "
        "still help with their quote. cannot_understand: you cannot make progress with "
        "them; they are asked to call again."
    )
    assert tools["decline_off_menu"] == (
        "They asked for something the menu does not cover. They are told it cannot be quoted here."
    )
    texts = [*rendered_texts(view), system_prompt(view), *tools.values()]
    for text in texts:
        for offer in ("person can help", "hand the call", "to a person", "connect you"):
            assert offer not in text.lower(), (offer, text)


# The fixed-line notes word for word, with the sample menu's name. Only some of
# them appear in a recorded request, so the replay cannot see a change to the
# others: a pronoun turned from "you" to "it" would put the speaker back outside
# the model.
FIXED_LINE_NOTE_TEXT = {
    "opening": (
        "You greeted them on behalf of Curbside Shine Mobile Detailing, told them the "
        "business is closed right now and that you are its automated after-hours assistant "
        "and can give them a quote, and asked how you can help."
    ),
    "one_moment": "No usable reply from you arrived, so you asked them to wait a moment.",
    "off_menu": (
        "You told them you cannot give a price for that here, and that their current "
        "quote has not changed."
    ),
    "off_menu_changed": "You told them you cannot give a price for that here.",
    "ask_vehicle": (
        "You asked them what kind of vehicle they have, because no vehicle class is set yet."
    ),
    "ask_package": (
        "You asked them which package they want, naming each package on the menu, "
        "because a vehicle class is set and no package is."
    ),
    "neutral": (
        "A sentence of your reply spoke about money, so it was not said. You told "
        "them instead that you can only give prices from the menu."
    ),
    "read_back_failed": "You told them the line is having trouble and asked them to call again.",
    "cannot_help": (
        "You told them you cannot help any further on this call and asked them to call again."
    ),
    "no_one_available": (
        "You told them no one is available right now because the business is closed, "
        "and that you can still help with their quote."
    ),
    "confirm_question": "You asked them whether the quote they heard is right.",
    "all_set": "You told them they are all set and thanked them for calling.",
}


def test_each_fixed_line_note_is_in_the_models_voice_word_for_word(view):
    # 17 (b): each note as the model reads it, in the rendered input.
    texts = rendered_texts(view)
    for kind in FIXED_LINE_KINDS:
        assert f"({FIXED_LINE_NOTE_TEXT[kind.value]})" in texts, kind
    assert set(FIXED_LINE_NOTE_TEXT) == {kind.value for kind in FIXED_LINE_KINDS}


def test_a_fixed_line_with_no_note_of_its_own_is_refused(view):
    # No fallback note: a fixed line the input cannot report in the model's
    # voice fails loudly rather than being shown in another one.
    with pytest.raises(KeyError):
        render([FixedLineSpoken("not_a_fixed_line"), CallerSpeech(1, "Hi.")], view)


# --- item 22 (b): the input never calls them "the caller" ---------------------------

# The two uses that are not prose: the label before their transcribed speech,
# which the system prompt names once to say what it marks, and the hand-off
# id `caller_asked`, which the whole-word match does not see.
LABEL = "Caller: "
PROMPT_LABEL = '"Caller:"'


def input_texts(view):
    """Every text the model is shown, by where it comes from: the system
    prompt, each tool description, and each text block and tool result of a
    request whose view holds every fixed line, each note of speech said for the
    model, and a proposal outcome for each reason, one of them unnamed."""
    named = RecordedProposal(ProposalName.SET_PACKAGE, "full")
    events = [
        *speech_events(),
        # The add-on question's note for one add-on is worded apart.
        AddOnsOffered(("odor_treatment",)),
        # So is the price line's for a quote that holds no add-on.
        PriceLineSpoken(SelectionView("suv", "full", ())),
        # So is the acknowledgement of a change that left the quote empty.
        ChangeAcknowledged(SelectionView(None, None, ())),
        CurrentQuote(SelectionView("suv", "full", ())),
        CallerSpeech(1, "Okay."),
        ModelReply(1, "Sure."),
        *(ProposalOutcome(1, i, named, False, reason) for i, reason in enumerate(Reason)),
        ProposalOutcome(
            1, len(Reason), RecordedProposal(None, None), False, Reason.UNKNOWN_PROPOSAL
        ),
        ProposalOutcome(1, len(Reason) + 1, named, True, Reason.CHANGED),
        CurrentQuote(SelectionView("suv", "full", ())),
        CallerSpeech(2, "Yes."),
    ]
    prompt = system_prompt(view)
    assert prompt.count(PROMPT_LABEL) == 1
    texts = [("system prompt", prompt.replace(PROMPT_LABEL, ""))]
    texts += [(f"description of {t['name']}", t["description"]) for t in tool_definitions(view)]
    for message in render(events, view):
        for block in message["content"]:
            if block["type"] == "text":
                text = block["text"]
                if message["role"] == "user" and text.startswith(LABEL):
                    text = text.removeprefix(LABEL)
                texts.append((f"{message['role']} text", text))
            elif block["type"] == "tool_result":
                texts.append(("tool result", block["content"]))
    return texts


def caller_words(texts):
    # The word as the reply screen reads it (6.3, "Sentences that name the
    # caller"), which owns what counts as the word.
    return [(source, text) for source, text in texts if names_the_caller(text)]


def test_the_input_reaches_every_note_reason_and_tool(view):
    # The texts the check below reads hold each source it is meant to cover.
    texts = input_texts(view)
    joined = "\n".join(text for _, text in texts)
    for kind in FIXED_LINE_KINDS:
        assert FIXED_LINE_NOTE_TEXT[kind.value] in joined, kind
    results = [text for source, text in texts if source == "tool result"]
    for reason in Reason:
        assert reason.value in results, reason
    assert "accepted: changed" in results
    assert any("named no tool you have" in text for _, text in texts)
    tools = {source for source, _ in texts if source.startswith("description of ")}
    assert tools == {f"description of {t['name']}" for t in tool_definitions(view)}
    notes = [t for _, t in texts if t.startswith("(") and not t.startswith(CURRENT_QUOTE)]
    assert len(notes) == len(speech_events()) + 3
    # Both forms of the note of an acknowledged change (item 28 (c)).
    assert (
        "(You told them what their quote holds: the vehicle class SUV (id suv), the add-on "
        "pet hair removal (id pet_hair).)"
    ) in notes
    assert (
        "(You told them you had taken the change, and that their quote holds nothing yet.)"
    ) in notes
    # Both forms of the add-on question's note and of the price line's
    # (item 32 (b)).
    assert sum(note.startswith("(You told them about the add-on ") for note in notes) == 1
    assert sum(note.startswith("(You told them about the add-ons ") for note in notes) == 1
    priced = [n for n in notes if n.startswith("(You told them what their quote costs so far")]
    assert len(priced) == 2
    assert sum(", with the add-on " in note for note in priced) == 1


def test_no_prompt_note_tool_or_result_calls_them_the_caller(view):
    # 22 (b)
    assert caller_words(input_texts(view)) == []
    flat = " ".join(system_prompt(view).split())
    assert (
        'Speak to them as "you" and of yourself as "I", and never speak of them in the '
        "third person."
    ) in flat
    assert "caller_asked" in flat
    assert "caller_asked" in json.dumps(tool_definitions(view))


@pytest.mark.parametrize("word", ["the caller", "The Callers", "the caller's"])
def test_the_caller_put_back_into_any_one_input_text_is_found(view, word):
    # 22 (b): the check fails for each source the input has, one at a time.
    texts = input_texts(view)
    for position, (source, text) in enumerate(texts):
        mutated = list(texts)
        mutated[position] = (source, f"{text} Tell {word} that.")
        assert caller_words(mutated) == [mutated[position]], source


def test_the_label_is_the_only_caller_word_a_speech_block_may_hold(view):
    # Only the label is let through: "caller" in the words after it is found.
    events = [CurrentQuote(SelectionView(None, None, ())), CallerSpeech(1, "Is the caller me?")]
    [message] = render(events, view)
    texts = [("user text", b["text"].removeprefix(LABEL)) for b in message["content"]]
    assert caller_words(texts) == [("user text", "Is the caller me?")]
