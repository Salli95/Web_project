import secrets
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from email_validator import validate_email
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_ENV_FILE,
        extra="ignore",
        hide_input_in_errors=True,
    )

    database_url: str
    secret_key: str = Field(min_length=32)
    access_token_minutes: int = Field(default=15, ge=1)
    sql_echo: bool = False
    graphql_introspection: bool = True

    env: Literal["development", "production"] = "development"
    frontend_origin: str = "http://localhost:3000"

    admin_email: str | None = None
    admin_password: str | None = None

    video_dir: str = "./videos"
    max_video_mb: int = Field(default=50, ge=1)

    ai_mode: Literal["mock", "live"] = "mock"
    openai_api_key: str = ""
    openai_base_url: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    gemini_api_key: str = ""
    gemini_embedding_model: str = ""
    embedding_dimensions: int = Field(default=512, ge=1)
    search_min_score: float = Field(default=0.25, ge=0.0, le=1.0)

    @model_validator(mode="before")
    @classmethod
    def local_key(cls, values: dict) -> dict:
        if (
            values.get("secret_key") == "generate-local"
            and values.get("env", "development") == "development"
        ):
            # Only the explicit local Compose flag triggers key provisioning.
            key = Path("/data/keys/jwt")
            if not key.is_file():
                with key.open("x", encoding="ascii") as file:
                    key.chmod(0o600)
                    file.write(secrets.token_hex(32))
            values["secret_key"] = key.read_text(encoding="ascii")
        return values

    @model_validator(mode="after")
    def production_settings(self):
        if self.is_production:
            if not self.admin_email or not 15 <= len(self.admin_password or "") <= 128:
                raise ValueError(
                    "Set ADMIN_EMAIL and ADMIN_PASSWORD (15–128 characters)"
                )
            self.admin_email = validate_email(
                self.admin_email.strip(),
                check_deliverability=False,
                test_environment=True,
            ).normalized.lower()
            if not self.allowed_origins or not all(
                o.startswith("https://") for o in self.allowed_origins
            ):
                raise ValueError("Set HTTPS FRONTEND_ORIGIN for production")
        return self

    @property
    def max_video_bytes(self) -> int:
        return self.max_video_mb * 1024 * 1024

    @property
    def allowed_origins(self) -> list[str]:
        origins = [
            o.strip().rstrip("/") for o in self.frontend_origin.split(",") if o.strip()
        ]
        for origin in origins:
            if origin == "*" or origin.lower() == "null":
                raise ValueError(
                    "FRONTEND_ORIGIN must list exact origins (not '*' or 'null')"
                )
        return origins

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def introspection_enabled(self) -> bool:
        return self.graphql_introspection and not self.is_production


settings = Settings()
