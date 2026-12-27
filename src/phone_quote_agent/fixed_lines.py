"""The fixed lines the call session speaks, other than the opening line (6.7)
and the price templates (6.3).

The contract sets what each line says, not its words, so the words are chosen
here. None of them states money (6.3): only the price templates do. Each
sentence ends with a full stop or a question mark, the form the committed
traces show Twilio reporting as played.
"""

from __future__ import annotations

from phone_quote_agent.session import Lines

FIXED_LINES = Lines(
    # 6.4 decline_off_menu, first form: it cannot quote that, the current quote
    # is unchanged, and a person can help if the caller wants.
    off_menu=(
        "I can't give a price for that here, and your current quote hasn't changed. "
        "A person can help with that if you'd like."
    ),
    # 6.4 decline_off_menu, second form, for a response that also changed the
    # quote: the same without a word on whether the quote changed.
    off_menu_changed=(
        "I can't give a price for that here. A person can help with that if you'd like."
    ),
    # 6.2a and 6.6, the trouble line: the closing line for `read_back_failed`
    # and `agent_unavailable`. The line is having trouble; please call again.
    read_back_failed="Sorry, this line is having trouble. Please call again.",
    # 6.6, the cannot-help line: the closing line for `cannot_understand`.
    cannot_help="Sorry, I can't help any further on this call. Please call again.",
    # 6.6: no one is available because the business is closed, and the agent
    # can still help with the quote. It promises nothing.
    no_one_available=(
        "No one is available right now because we're closed. I can still help you with your quote."
    ),
    # 6.3, the confirm question: whether the quote they heard is right.
    confirm_question="Does the quote you heard sound right?",
    # Section 7, model-failure row: the "one moment" line.
    one_moment="One moment, please.",
    # 6.4 say_price with no vehicle class set: asks what vehicle the caller has.
    ask_vehicle="What kind of vehicle do you have?",
    # 6.3 backstop: holds no amount and does not repeat what was held back.
    neutral="I can only give prices from the menu.",
)
