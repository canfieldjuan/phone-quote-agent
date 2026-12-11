"""Contract section 12 item 13: the generated TwiML sets exactly the attributes of
6.2b, and its welcome greeting is the opening line of 6.7 exactly. Section 6.7:
the opening line is fixed text, not configuration."""

import dataclasses
import xml.etree.ElementTree as ET

import pytest

from phone_quote_agent.opening import OPENING_LINE
from phone_quote_agent.session import CallSession, Lines, Timing
from phone_quote_agent.twiml import connect_twiml

# Copied by hand from the contract, not imported: the test must fail if the code
# drifts from the contract text.
CONTRACT_OPENING_LINE = (
    "Thanks for calling. I'm an automated assistant, and the prices I give are "
    "samples for a demo. What kind of vehicle do you have?"
)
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


def test_conversation_relay_sets_exactly_the_6_2b_attributes_and_the_6_7_greeting():
    relay = _relay_element(connect_twiml(RELAY_URL))
    assert relay.attrib == {
        "url": RELAY_URL,
        "welcomeGreeting": CONTRACT_OPENING_LINE,
        **CONTRACT_SETTINGS,
    }


def test_the_document_is_declared_utf8_xml():
    assert connect_twiml(RELAY_URL).startswith('<?xml version="1.0" encoding="UTF-8"?><Response>')


@pytest.mark.parametrize(
    "url",
    [
        'wss://quote.example.test/relay?a=1&b="2"',
        "wss://quote.example.test/<relay>",
        "wss://quote.example.test/it's",
    ],
)
def test_attribute_values_are_escaped_by_the_xml_library(url):
    """A value with XML-special characters comes back unchanged and adds nothing."""
    relay = _relay_element(connect_twiml(url))
    assert relay.attrib["url"] == url
    assert set(relay.attrib) == {"url", "welcomeGreeting", *CONTRACT_SETTINGS}


def test_the_opening_line_is_the_contract_text():
    assert OPENING_LINE == CONTRACT_OPENING_LINE


def test_the_opening_line_is_not_configuration():
    assert "opening" not in {f.name for f in dataclasses.fields(Lines)}


def _session(menu) -> CallSession:
    lines = Lines(
        off_menu="Off menu.",
        read_back_failed="Trouble.",
        one_moment="One moment.",
        ask_vehicle="Which vehicle?",
        neutral="Neutral.",
    )
    session = CallSession("CA-test", menu, lines, Timing(reply_deadline_seconds=4.0))
    session.start()
    return session


def test_the_session_tracks_the_contract_text_as_the_opening_speech(menu):
    """Reported played in Conversation Relay's shape, the 6.7 text matches the
    opening stretch with no mismatch and ends it."""
    session = _session(menu)
    half = len(CONTRACT_OPENING_LINE) // 2
    session.on_tokens_played(CONTRACT_OPENING_LINE[:half])
    session.on_tokens_played(CONTRACT_OPENING_LINE[half:])
    session.on_agent_speaking_off()
    assert session._speech.mismatches == 0
    assert not session._speech.in_progress


def test_other_text_reported_played_does_not_match_the_opening_speech(menu):
    """The control for the test above: a line that differs in one word mismatches."""
    session = _session(menu)
    session.on_tokens_played(CONTRACT_OPENING_LINE.replace("samples", "prices"))
    assert session._speech.mismatches == 1
