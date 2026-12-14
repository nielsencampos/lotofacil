"""The MCP server's prompts: templates a person picks in the host to start a conversation.

Their texts are in `texts/<language>.toml` (one file per language, same keys), in the server's
MCP_LANGUAGE, since a person reads their titles. Each one asks for description or validation
of the past, never a prediction, and repeats the ground rules in its own words.
"""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.prompts.base import Prompt

TEXTS = Path(__file__).resolve().parent / "texts"
FIRST_MONEY_CONTEST = 429

Section = Literal["fairness", "frequency", "odd", "sum", "runs", "winners", "money", "similarity"]


@cache
def texts(language: str) -> dict[str, Any]:
    return tomllib.loads((TEXTS / f"{language}.toml").read_text(encoding="utf-8"))


def fill(template: str, **values: object) -> str:
    """The template with each {{ name }} filled, without its surrounding blank lines. The
    placeholders are written as in the report's texts, which the text check reads as a word."""
    text = template.strip()
    for name, value in values.items():
        text = text.replace(f"{{{{ {name} }}}}", str(value))
    return text


def describe_contest(t: dict[str, Any]) -> Callable[..., str]:
    def prompt(contest_nbr: int) -> str:
        return fill(t["text"], contest_nbr=contest_nbr)

    return prompt


def explain_report_section(t: dict[str, Any]) -> Callable[..., str]:
    def prompt(section: Section) -> str:
        return fill(t["text"], section=section, hint=" ".join(t["hints"][section].split()))

    return prompt


def sales_vs_prize(t: dict[str, Any]) -> Callable[..., str]:
    def prompt(from_contest: int = FIRST_MONEY_CONTEST, to_contest: int | None = None) -> str:
        span = t["range_to_latest"] if to_contest is None else t["range"]
        span = fill(span, from_contest=from_contest, to_contest=to_contest)
        return fill(t["text"], range=span)

    return prompt


def check_a_claim(t: dict[str, Any]) -> Callable[..., str]:
    def prompt(claim: str) -> str:
        return fill(t["text"], claim=claim.strip())

    return prompt


PROMPTS = {
    "describe_contest": describe_contest,
    "explain_report_section": explain_report_section,
    "sales_vs_prize": sales_vs_prize,
    "check_a_claim": check_a_claim,
}


def register(mcp: MCPServer, language: str) -> None:
    """Add every prompt to the server, with its title, description and argument descriptions in
    the language."""
    for name, build in PROMPTS.items():
        t = texts(language)[name]
        prompt = Prompt.from_function(
            build(t), name=name, title=t["title"], description=t["description"]
        )
        prompt.arguments = [
            argument.model_copy(update={"description": t["arguments"][argument.name]})
            for argument in prompt.arguments or []
        ]
        mcp.add_prompt(prompt)
