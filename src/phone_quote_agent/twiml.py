"""The TwiML that connects a call to Conversation Relay: contract 6.2b and 6.7.

Built with ElementTree so every attribute value is escaped by the XML library,
never by string formatting.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from types import MappingProxyType

from phone_quote_agent.opening import opening_line

# 6.2b: exactly these attributes, besides `url` and the opening line. They are
# the settings of trace run 3. Changing one, or setting another attribute,
# needs a new trace and a review of 6.2b first.
CONVERSATION_RELAY_SETTINGS = MappingProxyType(
    {
        "language": "en-US",
        "partialPrompts": "true",
        "includeInPrompt": "turn-state",
        "dtmfDetection": "true",
        "events": "speaker-events tokens-played config-updated",
        "ignoreBackchannel": "true",
    }
)


def connect_twiml(relay_url: str, business_name: str) -> str:
    """The voice webhook's answer: connect the call to the relay socket, with
    the opening line for `business_name` as the welcome greeting (6.7)."""
    response = ET.Element("Response")
    connect = ET.SubElement(response, "Connect")
    ET.SubElement(
        connect,
        "ConversationRelay",
        {
            "url": relay_url,
            "welcomeGreeting": opening_line(business_name),
            **CONVERSATION_RELAY_SETTINGS,
        },
    )
    return '<?xml version="1.0" encoding="UTF-8"?>' + ET.tostring(response, encoding="unicode")
