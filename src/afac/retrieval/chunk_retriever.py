from afac.models import Document, Evidence, Question


class ChunkRetriever:
    async def retrieve(
        self,
        question: Question,
        doc_ids: list[str],
        top_k: int = 20,
    ) -> list[Evidence]:
        raise NotImplementedError

    def _score_chunk(
        self,
        question: Question,
        doc: Document,
        paragraph,
    ) -> float:
        raise NotImplementedError
