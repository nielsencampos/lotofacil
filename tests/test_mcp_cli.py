"""`lotofacil mcp` without the `mcp` extra: a one-line hint and exit code 1, not a traceback.

These tests need no extra and no database, so they run in every environment.
"""

from __future__ import annotations

import sys

import pytest
from typer.testing import CliRunner

import lotofacil
from lotofacil.cli import app


@pytest.fixture
def without(monkeypatch):
    """Make `import <name>` fail as if the package were not installed."""

    def hide(name: str) -> None:
        loaded = [
            m
            for m in sys.modules
            if m.startswith(("lotofacil.mcp_server", "lotofacil.dictionary", f"{name}."))
        ]
        for module in loaded:
            monkeypatch.delitem(sys.modules, module)
        # `from lotofacil import dictionary` would find the attribute left by an earlier import.
        monkeypatch.delattr(lotofacil, "dictionary", raising=False)
        monkeypatch.setitem(sys.modules, name, None)

    return hide


@pytest.mark.parametrize("missing", ["mcp", "yaml"])
def test_mcp_command_without_the_extra_says_how_to_install_it(without, missing):
    without(missing)
    result = CliRunner().invoke(app, ["mcp"])
    assert result.exit_code == 1
    assert "uv sync --extra mcp" in result.output
    assert not isinstance(result.exception, ModuleNotFoundError)


def test_mcp_command_does_not_hide_other_missing_modules(without):
    # Only the extra's own packages get the hint; any other import error is a real bug.
    # tomllib is the server's first import, so it fails before mcp is looked for.
    without("tomllib")
    result = CliRunner().invoke(app, ["mcp"])
    assert isinstance(result.exception, ModuleNotFoundError)
