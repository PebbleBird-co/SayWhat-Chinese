from app.models.enums import ReplyStrategy, ReplyTone


REPLY_RULES: dict[ReplyStrategy, str] = {
    ReplyStrategy.confirm_and_execute: (
        "Acknowledge, state the current understanding, propose a limited deliverable, state what "
        "will remain unchanged, and ask one low-cost confirmation question."
    ),
    ReplyStrategy.clarify_first: (
        "Acknowledge, state why one boundary matters, and ask at most two short questions before "
        "execution."
    ),
}

TONE_RULES: dict[ReplyTone, str] = {
    ReplyTone.polite: (
        "Use courteous, considerate wording and a gentle confirmation question."
    ),
    ReplyTone.direct: (
        "Use concise, plain wording and state the next action without unnecessary preamble."
    ),
    ReplyTone.professional: (
        "Use neutral workplace language with a clear action boundary and confirmation request."
    ),
}


def get_reply_rules(strategy: ReplyStrategy) -> str:
    return REPLY_RULES[strategy]


def get_tone_rules(tone: ReplyTone) -> str:
    return TONE_RULES[tone]
