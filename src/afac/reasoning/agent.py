from afac.models import AgentState


class ReasoningAgent:
    async def reason(self, state: AgentState) -> AgentState:
        raise NotImplementedError
