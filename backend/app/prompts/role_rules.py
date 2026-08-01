from app.models.enums import SpeakerRole


ROLE_RULES: dict[SpeakerRole, str] = {
    SpeakerRole.boss: (
        "Focus on expected result, priority, deadline, reporting checkpoint, acceptable "
        "scope, and whether a stage result is sufficient. Do not imply hostility or treat "
        "urgency as personal pressure."
    ),
    SpeakerRole.client: (
        "Focus on modification scope, deliverable, acceptance criteria, revision boundaries, "
        "references, and timeline. Do not expand scope or promise unlimited revisions."
    ),
    SpeakerRole.product_manager: (
        "Focus on user scenario, problem definition, requirement boundary, priority, acceptance "
        "condition, and dependencies. Do not invent user data or redesign the whole product."
    ),
    SpeakerRole.advisor: (
        "Focus on research question, logic, evidence, methodology, contribution, and the next "
        "academic action. Do not invent literature or experimental requirements."
    ),
    SpeakerRole.reviewer: (
        "Focus on the exact criticism, evidence needed, affected manuscript sections, possible "
        "clarification, citation, analysis or experiment, and response-letter strategy. Do not "
        "claim a new experiment is required when the comment is ambiguous."
    ),
}


def get_role_rules(role: SpeakerRole) -> str:
    return ROLE_RULES[role]
