"""The MCP server's prompts: templates a person picks in the host to start a conversation.

Their texts are in `texts/<language>.toml` (one file per language, same keys), in the server's
MCP_LANGUAGE, since a person reads their titles. Each one asks for description or validation
of the past, never a prediction, and repeats the ground rules in its own words.

Each function named after a prompt takes that prompt's table of the texts file and returns the
function the server runs when the host asks for it. The parameters of the returned function are
the prompt's arguments.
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
    """Read the prompts' texts in one language, once.

    Args:
        language: `en`, `pt-BR` or `es-419`: the name of a file in `texts/`.

    Returns:
        The parsed TOML: one table per prompt, by the names in `PROMPTS`.

    Raises:
        FileNotFoundError: There are no texts in that language.
    """
    return tomllib.loads((TEXTS / f"{language}.toml").read_text(encoding="utf-8"))


def fill(template: str, **values: object) -> str:
    """Fill a template's placeholders.

    They are written `{{ name }}`, as in the report's texts, which the text check reads as a word.

    Args:
        template: A text of the TOML files.
        **values: The value of each placeholder, by name. A placeholder given no value stays in
            the text as it is.

    Returns:
        The text, without the blank lines around it.
    """
    text = template.strip()
    for name, value in values.items():
        text = text.replace(f"{{{{ {name} }}}}", str(value))
    return text


def describe_contest(t: dict[str, Any]) -> Callable[..., str]:
    """Build the prompt that describes what one contest drew and paid.

    Args:
        t: The `describe_contest` table of the texts file.

    Returns:
        The function the server runs, from the prompt's arguments to its text.
    """

    def prompt(contest_nbr: int) -> str:
        """Write the message about contest `contest_nbr`."""
        return fill(t["text"], contest_nbr=contest_nbr)

    return prompt


def explain_report_section(t: dict[str, Any]) -> Callable[..., str]:
    """Build the prompt that explains one section of the statistics report.

    Args:
        t: The `explain_report_section` table of the texts file, with one hint per section.

    Returns:
        The function the server runs, from the prompt's arguments to its text.
    """

    def prompt(section: Section) -> str:
        """Write the message about a section, with its hint on which tools hold its data."""
        return fill(t["text"], section=section, hint=" ".join(t["hints"][section].split()))

    return prompt


def sales_vs_prize(t: dict[str, Any]) -> Callable[..., str]:
    """Build the prompt that compares the money collected with the accumulated prize.

    Args:
        t: The `sales_vs_prize` table of the texts file.

    Returns:
        The function the server runs, from the prompt's arguments to its text.
    """

    def prompt(from_contest: int = FIRST_MONEY_CONTEST, to_contest: int | None = None) -> str:
        """Write the message about a range of contests, both ends included, or up to the latest."""
        span = t["range_to_latest"] if to_contest is None else t["range"]
        span = fill(span, from_contest=from_contest, to_contest=to_contest)
        return fill(t["text"], range=span)

    return prompt


def check_a_claim(t: dict[str, Any]) -> Callable[..., str]:
    """Build the prompt that checks a claim about past draws against the data.

    Args:
        t: The `check_a_claim` table of the texts file.

    Returns:
        The function the server runs, from the prompt's arguments to its text.
    """

    def prompt(claim: str) -> str:
        """Write the message that quotes the claim and asks for a corrected test of it."""
        return fill(t["text"], claim=claim.strip())

    return prompt


PROMPTS = {
    "describe_contest": describe_contest,
    "explain_report_section": explain_report_section,
    "sales_vs_prize": sales_vs_prize,
    "check_a_claim": check_a_claim,
}


def register(mcp: MCPServer, language: str) -> None:
    """Add every prompt to the server.

    Args:
        mcp: The server to add them to.
        language: Language of the titles, the descriptions of the prompts and of their arguments,
            and the messages: `en`, `pt-BR` or `es-419`.

    Raises:
        FileNotFoundError: There are no texts in that language.
    """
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
