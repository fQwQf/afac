from afac.models import Evidence, Question


class EvidenceRanker:
    async def rank(
        self,
        question: Question,
        candidates: list[Evidence],
        top_k: int = 10,
    ) -> list[Evidence]:
        raise NotImplementedError
