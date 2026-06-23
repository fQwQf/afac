from afac.models import AgentState, Evidence, Question


class Compressor:
    async def compress(
        self,
        question: Question,
        evidence_pool: list[Evidence],
        budget: int,
    ) -> str:
        raise NotImplementedError


class ExtractiveCompressor(Compressor):
    async def compress(
        self,
        question: Question,
        evidence_pool: list[Evidence],
        budget: int,
    ) -> str:
        raise NotImplementedError


class HierarchicalCompressor(Compressor):
    async def compress(
        self,
        question: Question,
        evidence_pool: list[Evidence],
        budget: int,
    ) -> str:
        raise NotImplementedError


class BudgetAwareCompressor(Compressor):
    async def compress(
        self,
        question: Question,
        evidence_pool: list[Evidence],
        budget: int,
    ) -> str:
        raise NotImplementedError
