from afac.models import AgentState, Question


class FinancialQAPipeline:
    async def answer(self, question: Question) -> AgentState:
        raise NotImplementedError

    async def batch_answer(self, questions: list[Question]) -> list[AgentState]:
        raise NotImplementedError
