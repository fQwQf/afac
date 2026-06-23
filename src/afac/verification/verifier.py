from afac.models import AgentState


class AnswerNormalizer:
    def normalize(self, state: AgentState) -> str:
        raise NotImplementedError


class Verifier:
    async def verify(self, state: AgentState) -> AgentState:
        raise NotImplementedError
