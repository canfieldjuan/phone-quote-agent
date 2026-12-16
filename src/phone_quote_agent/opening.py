"""The opening line: contract section 6.7.

The words are fixed text, not configuration. Changing a word of them is a
revision of the contract that the operator accepts, so they are a constant
here and nothing reads them from settings. Only the business name comes from
configuration: the menu file's `business_name`, checked at startup with the
menu (contract section 3). The TwiML sends the line as the Conversation Relay
welcome greeting, and the call session tracks it as the stretch of agent
speech in progress from the moment of connection.
"""

_OPENING_LINE = (
    "Thanks for calling {business_name}. We're closed right now, but I'm the "
    "automated after-hours assistant, and I can give you a quote. How can I "
    "help you today?"
)


def opening_line(business_name: str) -> str:
    """The opening line for the business named in the menu file."""
    return _OPENING_LINE.format(business_name=business_name)
