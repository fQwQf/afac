from afac.models import AgentState, TokenUsage


class TokenAccountant:
    def __init__(self, total_budget: int) -> None:
        self.total_budget = total_budget
        self.used = TokenUsage()

    def charge(self, usage: TokenUsage) -> None:
        self.used.prompt_tokens += usage.prompt_tokens
        self.used.completion_tokens += usage.completion_tokens

    def remaining(self) -> int:
        return self.total_budget - self.used.total

    def is_within_budget(self, state: AgentState) -> bool:
        return self.remaining() > 0
