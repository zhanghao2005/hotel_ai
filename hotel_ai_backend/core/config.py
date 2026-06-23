from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ---- 阿里云百炼 ----
    DASHSCOPE_API_KEY: str = ""
    DASHSCOPE_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    LLM_MODEL: str = "qwen3-max"
    EMBEDDING_MODEL: str = "text-embedding-v4"

    # ---- 数据库 ----
    DATABASE_URL: str = "postgresql://postgresql:your_postgresql_password@localhost:5432/hotel"

    # ---- Redis ----
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379

    # ---- 知识库 ----
    KNOWLEDGE_PATH: str = "knowledge_base/hotel_policy.txt"

    # ---- 日志 ----
    LOG_LEVEL: str = "INFO"

    # ---- 应用 ----
    APP_TITLE: str = "AI Hotel Front Desk MVP"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
