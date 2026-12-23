"""Application configuration, loaded from environment variables (or a .env file)."""

from pathlib import Path
from typing import Literal

from psycopg.conninfo import make_conninfo
from pydantic_settings import BaseSettings, SettingsConfigDict

MCP_ROLE = "lotofacil_reader"


class Settings(BaseSettings):
    """Settings of the pipeline and the MCP server, with defaults for the local Docker database.

    Each field is read from the environment variable of the same name in upper case, then from the
    .env file in the current folder, then from its default. Relative paths also start from the
    current folder, so the commands are meant to run from the repository's root.

    Attributes:
        postgres_host: Host of the PostgreSQL server.
        postgres_port: Port the server listens on.
        postgres_db: Database name.
        postgres_user: Owner of the database, which loads the data and builds the report.
        postgres_password: The owner's password.
        lotofacil_api_base_url: Caixa API endpoint, without a trailing slash. A contest is
            `<url>/<number>`.
        lotofacil_data_dir: Folder of the raw JSON files, one per contest.
        holidays_api_base_url: BrasilAPI endpoint, without a trailing slash. A year is
            `<url>/<year>`.
        holidays_seed_path: CSV file of the holidays dbt seed.
        mcp_postgres_password: Password of the read-only role `MCP_ROLE` (created by
            sql/schema.sql), which the MCP server connects as, never as the owner above.
            `lotofacil init-db` sets it on the role.
        mcp_language: Language of the table and column descriptions and of the prompts the MCP
            server gives.
    """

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

    mcp_postgres_password: str = "lotofacil_reader"
    mcp_language: Literal["en", "pt-BR", "es-419"] = "en"

    def conninfo(self, user: str, password: str) -> str:
        """Build a libpq connection string to the configured database.

        psycopg builds it and quotes every value, so a password with spaces, quotes or `@` neither
        breaks it nor ends up in a parse error message.

        Args:
            user: Role to connect as.
            password: The role's password, in plain text.

        Returns:
            The connection string, password included: do not print or log it.
        """
        return make_conninfo(
            host=self.postgres_host,
            port=self.postgres_port,
            dbname=self.postgres_db,
            user=user,
            password=password,
        )

    @property
    def database_conninfo(self) -> str:
        """Connection string of the database owner, who can write (password included)."""
        return self.conninfo(self.postgres_user, self.postgres_password)

    @property
    def mcp_conninfo(self) -> str:
        """Connection string of the MCP server's read-only role (password included)."""
        return self.conninfo(MCP_ROLE, self.mcp_postgres_password)


settings = Settings()
