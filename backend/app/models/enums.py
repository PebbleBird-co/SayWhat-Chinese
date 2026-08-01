from enum import Enum


class SpeakerRole(str, Enum):
    boss = "boss"
    client = "client"
    product_manager = "product_manager"
    advisor = "advisor"
    reviewer = "reviewer"


class TaskContext(str, Enum):
    design = "design"
    writing = "writing"
    product = "product"
    development = "development"
    presentation = "presentation"
    research = "research"
    other = "other"


class ReplyTone(str, Enum):
    polite = "polite"
    direct = "direct"
    professional = "professional"


class ReplyStrategy(str, Enum):
    confirm_and_execute = "confirm_and_execute"
    clarify_first = "clarify_first"
