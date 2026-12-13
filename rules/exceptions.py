"""Safe, actionable deadline failures."""


class RuleError(ValueError):
    """No deadline can safely be computed."""


class UnverifiedRuleError(RuleError):
    """Rule is incomplete or unverified."""


class MissingFactsError(RuleError):
    """Exact clarification questions for the tenant."""

    def __init__(self, questions: list[str]) -> None:
        self.questions = questions
        super().__init__(" ".join(questions))
