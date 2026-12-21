from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_ENV_FILE,
        extra="ignore",
    )

    database_url: str
    secret_key: str = Field(min_length=32)
    access_token_minutes: int = 15
    sql_echo: bool = False
    graphql_introspection: bool = True

    env: Literal["development", "production"] = "development"
    frontend_origin: str = "http://localhost:3000"

    video_dir: str = "./videos"
    max_video_mb: int = Field(default=50, ge=1)

    ai_mode: Literal["mock", "live"] = "mock"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = Field(default=64, ge=1)
    search_min_score: float = Field(default=0.25, ge=0.0, le=1.0)

    @property
    def frontend_origins(self) -> list[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.frontend_origin.split(",")
            if origin.strip() and origin.strip() not in ("*", "null")
        ]

    @property
    def max_video_bytes(self) -> int:
        return self.max_video_mb * 1024 * 1024


settings = Settings()
