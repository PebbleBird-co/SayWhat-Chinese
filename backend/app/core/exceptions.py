class APIError(Exception):
    """Public API error with a stable code and safe message."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.headers = headers or {}


class LLMError(Exception):
    """Base exception for controlled LLM failures."""


class LLMTimeoutError(LLMError):
    """Raised when the provider does not respond before the timeout."""


class LLMUnavailableError(LLMError):
    """Raised when the provider cannot serve the request."""


class InvalidLLMResponseError(LLMError):
    """Raised when provider output cannot satisfy the response schema."""


class InvalidLLMJsonError(InvalidLLMResponseError):
    """Raised when provider output is not syntactically valid JSON."""


class SafetyValidationFailedError(InvalidLLMResponseError):
    """Raised when generated content remains unsafe or unusable."""

    def __init__(self, reasons: list[str]) -> None:
        super().__init__("Generated content failed safety validation.")
        self.reasons = reasons
