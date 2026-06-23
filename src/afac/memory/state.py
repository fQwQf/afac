from afac.models import AgentState, Stage, TokenUsage


class AgentStateMachine:
    async def run(self, state: AgentState) -> AgentState:
        raise NotImplementedError

    def transition(self, state: AgentState) -> Stage:
        raise NotImplementedError


class TokenAllocator:
    def allocate(self, state: AgentState, remaining_budget: int) -> dict[str, int]:
        raise NotImplementedError
