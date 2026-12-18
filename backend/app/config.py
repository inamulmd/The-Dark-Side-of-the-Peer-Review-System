from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    peerlens_password: SecretStr = Field(min_length=24)
    peerlens_test: bool = False
    web_origin: Literal["http://127.0.0.1:3000", "http://localhost:3000"] = "http://127.0.0.1:3000"
    db_port: int = 55432
    smtp_port: int = 11025
    session_hours: int = Field(default=12, ge=1, le=48)
    nlp_batch_size: int = Field(default=4, ge=1, le=12)
    nlp_max_chunks: int = Field(default=160, ge=1, le=512)
    coauthor_years: int = Field(default=3, ge=1, le=20)
    review_ai: bool = True
    review_chunk_tokens: int = Field(default=192, ge=64, le=192)
    review_overlap: int = Field(default=32, ge=0, le=32)

    @property
    def origin(self) -> str:
        return "http://127.0.0.1:3100" if self.peerlens_test else self.web_origin

    @property
    def mail_port(self) -> int:
        return 11026 if self.peerlens_test else self.smtp_port

    def url(self, *, migration: bool = False) -> URL:
        password = Owner().postgres_password if migration else self.peerlens_password
        return URL.create(
            "postgresql+psycopg",
            username="postgres" if migration else "peerlens_api",
            password=password.get_secret_value(),
            host="127.0.0.1",
            port=55433 if self.peerlens_test else self.db_port,
            database="peerlens_test" if self.peerlens_test else "peerlens",
        )


class Owner(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")
    postgres_password: SecretStr = Field(min_length=24)


@lru_cache
def settings() -> Settings:
    return Settings()
