"""Contract section 12 item 13: the generated TwiML sets exactly the attributes of
6.2b, and its welcome greeting is the opening line of 6.7 exactly, with the
menu's business name in place. Section 6.7: the words of the line are fixed
text, not configuration; only the business name comes from the menu file."""

import dataclasses
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from phone_quote_agent.menu import parse_menu
from phone_quote_agent.opening import opening_line
from phone_quote_agent.session import CallSession, Lines, Timing
from phone_quote_agent.twiml import connect_twiml

# Copied by hand from the contract, not imported: the test must fail if the code
# drifts from the contract text. The first is the line of 6.7 with the sample
# menu's name in place; the second is the same line for any name.
CONTRACT_OPENING_LINE = (
    "Thanks for calling Curbside Shine Mobile Detailing. We're closed right now, "
    "but I'm the automated after-hours assistant, and I can give you a quote. How "
    "can I help you today?"
)
CONTRACT_LINE_FOR = (
    "Thanks for calling {}. We're closed right now, but I'm the automated "
    "after-hours assistant, and I can give you a quote. How can I help you today?"
)
# Holds every character an XML attribute escapes (item 13's second case).
ESCAPED_NAME = 'Bo & Jo\'s "Shine" <Mobile> Detailing'
CONTRACT_SETTINGS = {
    "language": "en-US",
    "partialPrompts": "true",
    "includeInPrompt": "turn-state",
    "dtmfDetection": "true",
    "events": "speaker-events tokens-played config-updated",
    "ignoreBackchannel": "true",
}
RELAY_URL = "wss://quote.example.test/relay"


def _relay_element(twiml: str) -> ET.Element:
    """The one <ConversationRelay>, after checking the document has no other element."""
    response = ET.fromstring(twiml)
    assert response.tag == "Response"
    assert response.attrib == {}
    assert [child.tag for child in response] == ["Connect"]
    connect = response[0]
    assert connect.attrib == {}
    assert [child.tag for child in connect] == ["ConversationRelay"]
    relay = connect[0]
    assert list(relay) == []
    assert not (relay.text or "").strip()
    return relay


def test_conversation_relay_sets_exactly_the_6_2b_attributes_and_the_6_7_greeting(menu):
    relay = _relay_element(connect_twiml(RELAY_URL, menu.business_name))
    assert relay.attrib == {
        "url": RELAY_URL,
        "welcomeGreeting": CONTRACT_OPENING_LINE,
        **CONTRACT_SETTINGS,
    }


def test_the_document_is_declared_utf8_xml(menu):
    twiml = connect_twiml(RELAY_URL, menu.business_name)
    assert twiml.startswith('<?xml version="1.0" encoding="UTF-8"?><Response>')


@pytest.mark.parametrize(
    "url",
    [
        'wss://quote.example.test/relay?a=1&b="2"',
        "wss://quote.example.test/<relay>",
        "wss://quote.example.test/it's",
    ],
)
def test_attribute_values_are_escaped_by_the_xml_library(menu, url):
    """A value with XML-special characters comes back unchanged and adds nothing."""
    relay = _relay_element(connect_twiml(url, menu.business_name))
    assert relay.attrib["url"] == url
    assert set(relay.attrib) == {"url", "welcomeGreeting", *CONTRACT_SETTINGS}


def test_a_business_name_with_xml_special_characters_is_greeted_exactly(raw_menu):
    """Item 13's second case. The name is one the menu accepts, and the greeting
    parsed back from the TwiML is the line with that name, unchanged."""
    assert set("&<>\"'") <= set(ESCAPED_NAME)
    raw_menu["business_name"] = ESCAPED_NAME
    name = parse_menu(json.dumps(raw_menu)).business_name
    relay = _relay_element(connect_twiml(RELAY_URL, name))
    assert relay.attrib["welcomeGreeting"] == CONTRACT_LINE_FOR.format(ESCAPED_NAME)
    assert set(relay.attrib) == {"url", "welcomeGreeting", *CONTRACT_SETTINGS}


def test_the_opening_line_is_the_contract_text(menu):
    assert menu.business_name == "Curbside Shine Mobile Detailing"
    assert opening_line(menu.business_name) == CONTRACT_OPENING_LINE


def test_only_the_business_name_in_the_line_comes_from_the_menu(raw_menu):
    """Item 18 (b), the opening line's half: another name in the menu changes the
    line by that name and nothing else."""
    raw_menu["business_name"] = "Northside Auto Spa"
    name = parse_menu(json.dumps(raw_menu)).business_name
    assert opening_line(name) == CONTRACT_LINE_FOR.format("Northside Auto Spa")
    assert opening_line(name) != CONTRACT_OPENING_LINE


def test_the_opening_line_is_not_configuration():
    assert "opening" not in {f.name for f in dataclasses.fields(Lines)}


def _session(menu) -> CallSession:
    lines = Lines(
        off_menu="Off menu.",
        off_menu_changed="I can't quote that. A person can help.",
        read_back_failed="Trouble.",
        cannot_help="Sorry, I cannot help further on this call.",
        no_one_available="No one is available right now.",
        confirm_question="Is that quote right?",
        one_moment="One moment.",
        ask_vehicle="Which vehicle?",
        neutral="Neutral.",
    )
    session = CallSession("CA-test", menu, lines, Timing(reply_deadline_seconds=4.0))
    session.start()
    return session


def test_the_session_tracks_the_contract_text_as_the_opening_speech(menu):
    """Reported played in Conversation Relay's shape, the 6.7 text with the
    sample menu's name matches the opening stretch with no mismatch and ends it."""
    session = _session(menu)
    half = len(CONTRACT_OPENING_LINE) // 2
    session.on_tokens_played(CONTRACT_OPENING_LINE[:half])
    session.on_tokens_played(CONTRACT_OPENING_LINE[half:])
    session.on_agent_speaking_off()
    assert session._speech.mismatches == 0
    assert not session._speech.in_progress


def test_the_session_and_the_greeting_use_the_same_configured_name(raw_menu):
    """The TwiML greeting for a menu with another name, reported played, is the
    session's opening speech for that menu: one name, from the menu file, in
    both places."""
    raw_menu["business_name"] = "Northside Auto Spa"
    other = parse_menu(json.dumps(raw_menu))
    greeting = _relay_element(connect_twiml(RELAY_URL, other.business_name)).attrib[
        "welcomeGreeting"
    ]
    assert "Northside Auto Spa" in greeting
    session = _session(other)
    session.on_tokens_played(greeting)
    session.on_agent_speaking_off()
    assert session._speech.mismatches == 0
    assert not session._speech.in_progress


def test_other_text_reported_played_does_not_match_the_opening_speech(menu):
    """The control for the test above: a line that differs in one word mismatches."""
    session = _session(menu)
    session.on_tokens_played(CONTRACT_OPENING_LINE.replace("closed", "open"))
    assert session._speech.mismatches == 1


def test_nothing_is_dialed_after_the_relay(menu):
    # 6.6, item 31 (f): no <Connect> action, so nothing follows the `end`
    # message, and no number to dial is read from configuration.
    root = ET.fromstring(connect_twiml(RELAY_URL, menu.business_name))
    assert [child.tag for child in root] == ["Connect"]
    assert "action" not in root[0].attrib
    assert not root.findall(".//Dial") and not root.findall(".//Number")
    package = Path(__file__).resolve().parent.parent / "src" / "phone_quote_agent"
    for source in sorted(package.glob("*.py")):
        text = source.read_text().lower()
        assert "owner_number" not in text and "<dial" not in text, source.name
