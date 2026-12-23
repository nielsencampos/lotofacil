"""Application configuration, loaded from environment variables (or a .env file)."""

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings of the pipeline and the MCP server, with defaults for the repository's layout.

    Each field is read from the environment variable of the same name in upper case, then from the
    .env file in the current folder, then from its default. Relative paths also start from the
    current folder, so the commands are meant to run from the repository's root.

    Attributes:
        lotofacil_db_path: The committed DuckDB file, with gold and silver only, which the report
            and the MCP server read. The notebooks always open the default path.
        lotofacil_build_path: The work file dbt builds, with every layer. Git ignores it.
        lotofacil_api_base_url: Caixa API endpoint, without a trailing slash. A contest is
            `<url>/<number>`.
        lotofacil_data_dir: Folder of the raw JSON files, one per contest.
        holidays_api_base_url: BrasilAPI endpoint, without a trailing slash. A year is
            `<url>/<year>`.
        holidays_seed_path: CSV file of the holidays dbt seed.
        mcp_language: Language of the table and column descriptions and of the prompts the MCP
            server gives.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    lotofacil_db_path: Path = Path("data/lotofacil.duckdb")
    lotofacil_build_path: Path = Path("dbt/target/build.duckdb")

    lotofacil_api_base_url: str = "https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil"
    lotofacil_data_dir: Path = Path("data/raw")

    holidays_api_base_url: str = "https://brasilapi.com.br/api/feriados/v1"
    holidays_seed_path: Path = Path("dbt/seeds/holidays.csv")

    mcp_language: Literal["en", "pt-BR", "es-419"] = "en"


settings = Settings()
