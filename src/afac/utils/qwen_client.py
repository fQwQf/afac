from openai import AsyncOpenAI

from afac.config import settings


class QwenClient:
    def __init__(self) -> None:
        self.client = AsyncOpenAI(
            api_key=settings.DASHSCOPE_API_KEY,
            base_url=settings.QWEN_BASE_URL,
        )

    async def chat(
        self,
        model: str,
        messages: list[dict],
        temperature: float = 0.0,
        response_format: dict | None = None,
    ) -> tuple[str, dict]:
        raise NotImplementedError
