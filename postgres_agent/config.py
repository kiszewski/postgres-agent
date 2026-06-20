from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str | None = None
    pghost: str | None = None
    pgport: int = 5433
    pgdatabase: str | None = None
    pguser: str | None = None
    pgpassword: str | None = None

    pgschema: str = "public"
    pgtable_allowlist: str = ""

    google_api_key: str = ""
    google_model: str = "gemma-4-31b-it"

    agent_top_k: int = 5
    example_question: str | None = None

    @model_validator(mode="after")
    def validate_database_config(self) -> "Settings":
        if not self.database_url and not all(
            [self.pghost, self.pgdatabase, self.pguser, self.pgpassword]
        ):
            raise ValueError(
                "Set DATABASE_URL or all of PGHOST, PGDATABASE, PGUSER, PGPASSWORD"
            )
        return self

    @property
    def connection_url(self) -> str:
        if self.database_url:
            return self.database_url
        return (
            f"postgresql://{self.pguser}:{self.pgpassword}"
            f"@{self.pghost}:{self.pgport}/{self.pgdatabase}"
        )

    @property
    def allowed_schemas(self) -> list[str]:
        return [s.strip() for s in self.pgschema.split(",") if s.strip()]

    @property
    def allowed_tables(self) -> list[str] | None:
        if not self.pgtable_allowlist.strip():
            return None
        return [t.strip() for t in self.pgtable_allowlist.split(",") if t.strip()]

    @property
    def default_schema(self) -> str:
        return self.allowed_schemas[0]


@lru_cache
def get_settings() -> Settings:
    return Settings()
