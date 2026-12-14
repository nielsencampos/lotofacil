"""Application configuration, loaded from environment variables (or a .env file)."""

from pathlib import Path
from typing import Literal

from psycopg.conninfo import make_conninfo
from pydantic_settings import BaseSettings, SettingsConfigDict

MCP_ROLE = "lotofacil_reader"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "lotofacil"
    postgres_user: str = "lotofacil"
    postgres_password: str = "lotofacil"

    lotofacil_api_base_url: str = "https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil"
    lotofacil_data_dir: Path = Path("data/raw")

    holidays_api_base_url: str = "https://brasilapi.com.br/api/feriados/v1"
    holidays_seed_path: Path = Path("dbt/seeds/holidays.csv")

    # The MCP server (`lotofacil mcp`) connects as the read-only role MCP_ROLE (created by
    # sql/schema.sql), never as the owner above.
    mcp_postgres_password: str = "lotofacil_reader"
    # Language of the table and column descriptions the MCP server gives.
    mcp_language: Literal["en", "pt-BR", "es-419"] = "en"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def mcp_conninfo(self) -> str:
        # Built by psycopg, which quotes every value: a password with spaces, quotes or `@`
        # neither breaks the connection nor ends up in a parse error message.
        return make_conninfo(
            host=self.postgres_host,
            port=self.postgres_port,
            dbname=self.postgres_db,
            user=MCP_ROLE,
            password=self.mcp_postgres_password,
        )


settings = Settings()
