"""全局配置，使用 Pydantic Settings 从 .env 加载。"""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DASHSCOPE_API_KEY: str = Field(default="")
    QWEN_BASE_URL: str = Field(
        default="https://dashscope.aliyuncs.com/compatible-mode/v1"
    )

    QWEN_REASONING_MODEL: str = Field(default="qwen3.6-plus")
    QWEN_MIDDLE_MODEL: str = Field(default="qwen-plus")
    QWEN_LIGHT_MODEL: str = Field(default="qwen-turbo")

    TOTAL_TOKEN_BUDGET: int = Field(default=5_000_000)
    SAFETY_MARGIN: float = Field(default=0.85)

    DATA_DIR: Path = Field(default=Path("./data/public_dataset_upload"))
    PROCESSED_DIR: Path = Field(default=Path("./processed_data"))
    OUTPUT_DIR: Path = Field(default=Path("./output"))
    LOG_DIR: Path = Field(default=Path("./logs"))
    CACHE_DIR: Path = Field(default=Path("./processed_data/cache"))

    MAX_RETRIES: int = Field(default=2)
    CONCURRENCY: int = Field(default=5)

    @property
    def effective_budget(self) -> int:
        return int(self.TOTAL_TOKEN_BUDGET * self.SAFETY_MARGIN)

    @property
    def per_question_budget(self) -> int:
        return self.effective_budget // 200


settings = Settings()
