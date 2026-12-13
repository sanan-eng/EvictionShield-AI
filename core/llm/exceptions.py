"""Errors that never include provider payloads."""


class LLMError(RuntimeError):
    pass


class RateLimitError(LLMError):
    pass


class ProviderAccessError(LLMError):
    """Sanitized permanent request rejection, safe to report by status."""

    def __init__(self, status: int) -> None:
        self.status = status
        super().__init__(f"Provider HTTP status {status}")
