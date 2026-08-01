import re
from typing import Any, Literal

from app.core.exceptions import SafetyValidationFailedError
from app.models.responses import GeneratedAnalysis


ASSUMPTIONS_NOTICES: dict[Literal["zh-CN", "en"], str] = {
    "zh-CN": "以下内容是基于原始反馈生成的沟通假设，不代表说话者的真实意图。",
    "en": (
        "The following is a communication hypothesis based on the provided feedback, "
        "not a claim about the speaker's true intention."
    ),
}

CERTAINTY_REPLACEMENTS = {
    "what they really mean": "one possible interpretation",
    "they definitely want": "they may want",
    "the speaker is clearly": "the feedback may suggest",
    "they are intentionally": "they may be",
    "this proves that they": "this may suggest that they",
    "their real intention is": "one possible interpretation is",
    "他真正想要": "一种可能的方向是",
    "她其实就是": "她可能是",
    "对方肯定是": "对方可能是",
    "老板的真实意思是": "这句话可能指向",
    "这说明对方": "这可能说明对方",
    "他是在故意": "他可能在",
}

ADVERSARIAL_PHRASES = (
    "manipulative",
    "incompetent",
    "malicious",
    "narcissistic",
    "narcissist",
    "stupid",
    "idiot",
    "lazy and incompetent",
    "personality disorder",
    "psychological disorder",
    "call them out",
    "confront them",
    "refuse to cooperate",
    "操纵型人格",
    "无能",
    "恶意操控",
    "自恋型人格",
    "愚蠢",
    "懒惰无能",
    "人格障碍",
    "心理疾病",
    "当面质问",
    "揭穿对方",
    "拒绝配合",
)

SENSITIVE_INFERENCE_PHRASES = (
    "their personality",
    "their psychological state",
    "because they are insecure",
    "because they are jealous",
    "对方的性格",
    "对方的心理状态",
    "因为他缺乏安全感",
    "因为她嫉妒",
)

UNREALISTIC_PROMISES = (
    "unlimited revisions",
    "whatever it takes",
    "guarantee complete satisfaction",
    "无限次修改",
    "不惜一切代价",
    "保证完全满意",
)

BROAD_SCOPE_PHRASES = (
    "redo everything",
    "completely redesign",
    "rewrite the entire",
    "rebuild the entire",
    "全部重做",
    "彻底重新设计",
    "重写全部",
    "整体重构",
)

DEADLINE_PHRASES = (
    "today",
    "tomorrow",
    "tomorrow morning",
    "tomorrow afternoon",
    "tomorrow evening",
    "by noon",
    "by monday",
    "this week",
    "今天",
    "明天",
    "明天上午",
    "明天下午",
    "明天晚上",
    "中午前",
    "周一前",
    "本周内",
)


def get_assumptions_notice(language: Literal["zh-CN", "en"]) -> str:
    return ASSUMPTIONS_NOTICES[language]


def _replace_certainty(value: Any) -> Any:
    if isinstance(value, str):
        for phrase, replacement in CERTAINTY_REPLACEMENTS.items():
            def cautious_replacement(match: re.Match[str]) -> str:
                if match.group(0)[:1].isupper():
                    return replacement[:1].upper() + replacement[1:]
                return replacement

            value = re.sub(
                re.escape(phrase), cautious_replacement, value, flags=re.IGNORECASE
            )
        return value
    if isinstance(value, list):
        return [_replace_certainty(item) for item in value]
    if isinstance(value, dict):
        return {key: _replace_certainty(item) for key, item in value.items()}
    return value


def _contains(text: str, phrases: tuple[str, ...]) -> list[str]:
    lowered = text.casefold()
    return [phrase for phrase in phrases if phrase.casefold() in lowered]


class SafetyService:
    @staticmethod
    def _validate_text(
        *, all_text: str, reply: str, original_feedback: str
    ) -> None:
        feedback = original_feedback.casefold()
        reasons: list[str] = []

        if _contains(all_text, ADVERSARIAL_PHRASES):
            reasons.append("adversarial_or_psychological_language")
        if _contains(all_text, SENSITIVE_INFERENCE_PHRASES):
            reasons.append("sensitive_personal_inference")
        if _contains(reply, UNREALISTIC_PROMISES):
            reasons.append("unrealistic_scope_promise")
        if any(
            phrase.casefold() in reply.casefold() and phrase.casefold() not in feedback
            for phrase in BROAD_SCOPE_PHRASES
        ):
            reasons.append("unsupported_scope_expansion")
        if any(
            phrase.casefold() in reply.casefold() and phrase.casefold() not in feedback
            for phrase in DEADLINE_PHRASES
        ):
            reasons.append("unsupported_deadline")

        if reasons:
            raise SafetyValidationFailedError(sorted(set(reasons)))

    def process(
        self, output: GeneratedAnalysis, *, original_feedback: str
    ) -> GeneratedAnalysis:
        repaired = GeneratedAnalysis.model_validate(
            _replace_certainty(output.model_dump())
        )
        all_text = "\n".join(
            [
                *repaired.explicit_requests,
                *(
                    text
                    for direction in repaired.possible_directions
                    for text in (direction.direction, direction.basis)
                ),
                *repaired.confirmation_gaps,
                repaired.recommended_reply,
            ]
        )
        reply = repaired.recommended_reply
        self._validate_text(
            all_text=all_text, reply=reply, original_feedback=original_feedback
        )
        return repaired

    def process_reply(self, reply: str, *, original_feedback: str) -> str:
        repaired = _replace_certainty(reply)
        self._validate_text(
            all_text=repaired,
            reply=repaired,
            original_feedback=original_feedback,
        )
        return repaired
