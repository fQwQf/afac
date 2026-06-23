from afac.models import Question


class DocSelector:
    async def select(self, question: Question) -> list[str]:
        raise NotImplementedError


class GivenDocSelector(DocSelector):
    async def select(self, question: Question) -> list[str]:
        return question.doc_ids or []


class BlindDocSelector(DocSelector):
    async def select(self, question: Question) -> list[str]:
        raise NotImplementedError
