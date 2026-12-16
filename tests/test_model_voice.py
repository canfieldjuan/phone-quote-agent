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
    CurrentQuote,
    FixedLineSpoken,
    PriceSpoken,
    QuoteRead,
    SelectionView,
    menu_view,
)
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
    line, a price answer, the add-on question and a read-back."""
    suv_full = SelectionView("suv", "full", ())
    return [
        *(FixedLineSpoken(kind.value) for kind in FIXED_LINE_KINDS),
        PriceSpoken("clay_wax", "suv"),
        AddOnsOffered(("pet_hair", "engine_bay")),
        QuoteRead(2, suv_full),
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
    assert (
        "You are the voice the caller hears: what you write is said to the caller "
        "as your own words."
    ) in flat
    assert 'Speak to the caller as "you" and of yourself as "I".' in flat
    assert "Never describe the caller, the call or the quote the way a note does." in flat
    # A price answer and the read-back are said for the model.
    assert (
        "call say_price, and the price is said for you, in your voice, right after your reply."
    ) in flat
    assert (
        "When the quote is complete and the caller has answered the add-on question, "
        "the read-back is said for you on its own."
    ) in flat
    assert "Lines in parentheses are notes about what you said to the caller" in flat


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


# The fixed-line notes word for word, with the sample menu's name. Only some of
# them appear in a recorded request, so the replay cannot see a change to the
# others: a pronoun turned from "you" to "it" would put the speaker back outside
# the model.
FIXED_LINE_NOTE_TEXT = {
    "opening": (
        "You greeted the caller on behalf of Curbside Shine Mobile Detailing, told them the "
        "business is closed right now and that you are its automated after-hours assistant "
        "and can give them a quote, and asked how you can help."
    ),
    "one_moment": "No usable reply from you arrived, so you asked the caller to wait a moment.",
    "off_menu": (
        "You told the caller you cannot give a price for that here, that their current "
        "quote has not changed, and that a person can help if they want."
    ),
    "ask_vehicle": (
        "You asked the caller what kind of vehicle they have, because no vehicle class is set yet."
    ),
    "ask_package": (
        "You asked the caller which package they want, naming each package on the menu, "
        "because a vehicle class is set and no package is."
    ),
    "neutral": (
        "A sentence of your reply spoke about money, so it was not said. You told the "
        "caller instead that you can only give prices from the menu."
    ),
    "read_back_failed": "You told the caller the line is having trouble and a person will help.",
    "add_on_follow_up": (
        "You asked the caller whether they would like to add the add-on or add-ons "
        "you just gave the price of."
    ),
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
