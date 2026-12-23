"""Command-line interface for the Lotofacil data pipeline.

Typer prints each command's docstring in `lotofacil <command> --help`, so those are plain prose
and each parameter is explained in its own `help=` text. A failure a command foresees prints one
line to stderr and exits with code 1; wrong options exit with code 2.
"""

from __future__ import annotations

from json import JSONDecodeError
from pathlib import Path

import httpx
import typer

from lotofacil import fetch as fetch_module
from lotofacil import holidays as holidays_module
from lotofacil import load as load_module
from lotofacil import publish as publish_module
from lotofacil.settings import settings

app = typer.Typer(help="Fetch Lotofacil draw results and load them into DuckDB.")

# A firewall's block page can come with status 200: then the answer is not JSON.
_API_ERRORS = (httpx.HTTPError, JSONDecodeError)


@app.command()
def fetch(
    contest: int | None = typer.Option(None, help="Single contest number to fetch."),
    start: int | None = typer.Option(None, help="First contest number of a range to fetch."),
    end: int | None = typer.Option(None, help="Last contest number of a range to fetch."),
    latest: bool = typer.Option(False, help="Fetch only the most recent contest."),
    data_dir: Path | None = typer.Option(None, help="Directory to save JSON files into."),
) -> None:
    """Fetch one contest, a range of contests, or the latest contest from the API.

    A contest the API has not published in full yet is not saved: the command stops there.
    """
    try:
        _fetch(contest, start, end, latest, data_dir)
    except fetch_module.IncompleteContestError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from error
    except _API_ERRORS as error:
        raise _api_failure("Caixa API", "nothing was saved after it", error) from error


def _api_failure(source: str, effect: str, error: Exception) -> typer.Exit:
    """Print an API error, and what it left undone, on one line of stderr; give the exit to raise.

    Only the first line of httpx's message is kept: the second is a link about the status code.
    """
    reason = str(error).partition("\n")[0]
    typer.echo(f"{source} error, {effect}: {reason}", err=True)
    return typer.Exit(1)


def _fetch(
    contest: int | None, start: int | None, end: int | None, latest: bool, data_dir: Path | None
) -> None:
    """Save what the `fetch` options ask for and print where it went.

    The first option that applies wins: `latest`, then `contest`, then `start` with `end`.

    Args:
        contest: Single contest to fetch. A file already saved for it is replaced.
        start: First contest of a range, inclusive.
        end: Last contest of a range, inclusive. Contests of the range already saved are skipped.
        latest: Whether to fetch only the most recent contest.
        data_dir: Folder of the JSON files. None uses the one in the settings.

    Raises:
        typer.BadParameter: No option says what to fetch, or a range lacks one of its ends.
        IncompleteContestError: The API has not published a contest in full yet. The contests of
            the range before it stay saved.
        httpx.HTTPError: The API could not be reached or answered with an error status.
    """
    if latest:
        path = fetch_module.save_latest(data_dir)
        typer.echo(f"Saved latest contest to {path}")
    elif contest is not None:
        path = fetch_module.save_contest(contest, data_dir)
        typer.echo(f"Saved contest {contest} to {path}")
    elif start is not None and end is not None:
        paths = fetch_module.save_range(start, end, data_dir)
        folder = data_dir or settings.lotofacil_data_dir
        typer.echo(f"Saved {len(paths)} contest(s) ({start}-{end}) to {folder}")
    else:
        raise typer.BadParameter("Provide --latest, --contest, or both --start and --end.")


@app.command()
def load(
    data_dir: Path | None = typer.Option(None, help="Directory to read JSON files from."),
) -> None:
    """Load every JSON file in the data directory into the work database."""
    try:
        loaded = load_module.load_directory(data_dir)
    except load_module.NoContestsError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from error
    typer.echo(f"Loaded {len(loaded)} contest(s) into transient.raw")


@app.command()
def publish(
    check: bool = typer.Option(False, help="Write nothing; fail if the tables differ."),
) -> None:
    """Write gold and silver, as dbt built them, to the committed database file."""
    if not check:
        typer.echo(f"Published {len(publish_module.publish())} tables")
    elif found := publish_module.differences():
        typer.echo("\n".join([*found, "Out of date. Run: ./rebuild.sh"]), err=True)
        raise typer.Exit(1)


@app.command()
def update(
    data_dir: Path | None = typer.Option(None, help="Directory to save/read JSON files."),
    skip_load: bool = typer.Option(
        False, "--skip-load", help="Only fetch, don't load the database."
    ),
) -> None:
    """Fetch every new contest since the last one saved and load every saved one.

    The load runs even when nothing new was fetched: files already saved may not be loaded yet.
    """
    try:
        fetched, waiting = fetch_module.sync_new_contests(data_dir)
    except _API_ERRORS as error:
        raise _api_failure("Caixa API", "nothing was saved after it", error) from error
    if waiting is not None:
        typer.echo(f"Contest {waiting} is not published in full yet; it will be fetched later")
    if fetched:
        typer.echo(f"Fetched {len(fetched)} new contest(s): {fetched[0]}-{fetched[-1]}")
    else:
        typer.echo("No new contests found")

    if not skip_load:
        load(data_dir)


@app.command()
def holidays(
    start_year: int = typer.Option(holidays_module.FIRST_YEAR, help="First year to include."),
    end_year: int | None = typer.Option(None, help="Last year to include (default: next year)."),
    output: Path | None = typer.Option(None, help="CSV file to write (default: the dbt seed)."),
) -> None:
    """Rebuild the holidays dbt seed from BrasilAPI's national holiday calendar."""
    try:
        path, count = holidays_module.write_seed(start_year, end_year, output)
    except _API_ERRORS as error:
        raise _api_failure("BrasilAPI", "the holidays file was not changed", error) from error
    typer.echo(f"Wrote {count} holiday(s) to {path}")


@app.command()
def report(
    output: Path = typer.Option(Path("docs/report"), help="Folder to write the report to."),
    check: bool = typer.Option(False, help="Write nothing; fail if the report is out of date."),
) -> None:
    """Build the statistics report (English, pt-BR and es-419) from the gold tables. No network."""
    from lotofacil.report.build import build

    changed = build(output, check=check)
    if check and changed:
        names = ", ".join(str(p) for p in changed)
        typer.echo(f"Out of date: {names}. Run: uv run lotofacil report", err=True)
        raise typer.Exit(1)
    for path in [] if check else changed:
        typer.echo(f"Wrote {path}")


@app.command()
def mcp() -> None:
    """Serve the gold and silver tables, read-only, to an MCP host over stdio."""
    try:
        from lotofacil.mcp_server.server import main
    except ModuleNotFoundError as error:
        if (error.name or "").split(".")[0] not in ("mcp", "yaml"):
            raise
        typer.echo("The MCP server needs its extra: uv sync --extra mcp", err=True)
        raise typer.Exit(1) from error
    main()


if __name__ == "__main__":
    app()
