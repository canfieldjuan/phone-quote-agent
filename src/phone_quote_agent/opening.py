"""The opening line: contract section 6.7.

Fixed text, not configuration. Changing a word of it is a revision of the
contract that the operator accepts, so it is a constant here and nothing reads
it from settings. The TwiML sends it as the Conversation Relay welcome
greeting, and the call session tracks it as the stretch of agent speech in
progress from the moment of connection.
"""

OPENING_LINE = (
    "Thanks for calling. I'm an automated assistant, and the prices I give are "
    "samples for a demo. What kind of vehicle do you have?"
)
