"""Checks the grammar and spelling of the translated docs with LanguageTool.

codespell only knows English, so the Brazilian Portuguese (`*.pt-BR.md`) and Latin American
Spanish (`*.es-419.md`) files get this check instead, and so do the texts kept in TOML
(`*pt-BR.toml`, `*es-419.toml`: the report and the data dictionary). Each file goes through a
local LanguageTool server's HTTP API in its language (es-419 as LanguageTool's `es`, which has
no Latin American variant), and any match that `scripts/text_check.toml` does not allow fails
the check. Markdown that is not prose (code, link targets, HTML, Jinja tags, table rules, file
and column names) is not checked. A fenced block marked `text` is prose, such as the session
prompt, and is checked. In a TOML file only the strings are prose, each one its own paragraph.

Start the server first (`scripts/languagetool.sh`, which needs Java 17 or newer), then:

    uv run python scripts/check_text.py [--url http://127.0.0.1:8081] [files...]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tomllib
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "scripts" / "text_check.toml"
# Each language: the code LanguageTool knows it by and the files written in it.
LANGUAGES = {
    "pt-BR": (
        "pt-BR",
        ("*.pt-BR.md", "docs/**/*.pt-BR.md", "scripts/*pt-BR.toml", "src/**/pt-BR.toml"),
    ),
    "es-419": (
        "es",
        ("*.es-419.md", "docs/**/*.es-419.md", "scripts/*es-419.toml", "src/**/es-419.toml"),
    ),
}

# Markdown that is not prose, by what it stands for in a sentence: a word (inline code, URLs,
# a link whose text is a URL, snake_case, file names and paths), a paragraph break (a table
# cell bar and its padding) or nothing (comments, HTML, link brackets and targets, table rules,
# heading, list and emphasis marks, indentation, GitHub alert markers). A Jinja value ({{ x }})
# and an HTML <code> span read as a word, and a Jinja tag ({% if %}) as a paragraph break, since
# the branches of an if/else would otherwise read as one sentence.
_TARGET = r"\]\((?:[^()\n]|\([^()\n]*\))*\)"
MARKUP = re.compile(
    r"(?P<word>`[^`\n]*(?:\n[^`\n]*)?`|<https?://[^>\n]+>|https?://[^\s)]+"
    rf"|\[[^\]\s]*[./][^\]\s]*{_TARGET}|\b\w+_\w+\b"
    r"|[\w.*/-]+\.(?:md|json|sql|yml|yaml|toml|py|sh|csv|svg|png|lock)\b"
    r"|(?<![\w/])\.?[\w.-]+/(?:[\w.*-]+/?)*"
    r"|\{\{.*?\}\}|<code>[^<]*</code>)"
    r"|(?P<tag>\{%.*?%\})"
    r"|(?P<none><!--.*?-->|<[^>\n]+>|!?\[(?=[^\]\n]*\]\()"
    rf"|{_TARGET}"
    r"|^[ \t>]*\|?(?:[ \t]*:?-+:?[ \t]*\|)+[ \t]*:?-*:?[ \t]*$"
    r"|^>[ \t]*\[![A-Z]+\]|^[ \t]*>[ \t]?"
    r"|^#{1,6} |^[ \t]*(?:[-*]|\d+\.) |^[ \t]+|\*\*?)"
    r"|(?P<cell>[ \t]*\|[ \t]*)",
    re.DOTALL | re.MULTILINE,
)
STANDS_FOR = {"word": "X", "none": "", "cell": "\n\n", "tag": "\n\n"}
FENCE = re.compile(r"^[ \t]*```(\w*)[ \t]*$")
WORD = re.compile(r"[\w'’-]+")
# A chunk of text: (is_markup, chunk, what LanguageTool reads in its place).
Part = tuple[bool, str, str]


def split_inline(text: str) -> list[Part]:
    """Splits prose into text and inline-markup chunks.

    Args:
        text: Markdown with no fenced code block.

    Returns:
        The chunks, which join back into the text.
    """
    parts: list[Part] = []
    last = 0
    for m in MARKUP.finditer(text):
        if m.start() > last:
            parts.append((False, text[last : m.start()], ""))
        parts.append((True, m.group(), STANDS_FOR[m.lastgroup or "none"]))
        last = m.end()
    if last < len(text):
        parts.append((False, text[last:], ""))
    return parts


def split_markdown(text: str) -> list[Part]:
    """Splits a Markdown file into prose and markup chunks.

    Fenced code blocks are markup and read as a paragraph break, except blocks marked `text`,
    whose fences are markup and whose content is prose.

    Args:
        text: The whole file.

    Returns:
        The chunks, which join back into the text.
    """
    parts: list[Part] = []
    prose: list[str] = []
    code: list[str] | None = None
    in_text_block = False
    for line in text.splitlines(keepends=True):
        fence = FENCE.match(line.rstrip("\n"))
        if code is not None:
            code.append(line)
            if fence and not fence.group(1):
                parts.append((True, "".join(code), "\n\n"))
                code = None
            continue
        if fence and in_text_block and not fence.group(1):
            parts += split_inline("".join(prose))
            parts.append((True, line, "\n\n"))
            prose, in_text_block = [], False
        elif fence and fence.group(1) == "text":
            parts += split_inline("".join(prose))
            parts.append((True, line, "\n\n"))
            prose, in_text_block = [], True
        elif fence:
            parts += split_inline("".join(prose))
            prose, code = [], [line]
        else:
            prose.append(line)
    parts += split_inline("".join(prose))
    if code is not None:  # an unclosed fence: keep it as markup
        parts.append((True, "".join(code), "\n\n"))
    return parts


TOML_STRING = re.compile(
    r'"""(.*?)"""|\'\'\'(.*?)\'\'\'|"((?:[^"\\\n]|\\.)*)"|\'([^\'\n]*)\'', re.DOTALL
)


def split_toml(text: str) -> list[Part]:
    """Splits a TOML file into prose (the contents of its strings) and markup (everything else).

    Args:
        text: The whole file.

    Returns:
        The chunks, which join back into the text.
    """
    parts: list[Part] = []
    last = 0
    for m in TOML_STRING.finditer(text):
        group = next(i for i in range(1, 5) if m.group(i) is not None)
        start, end = m.start(group), m.end(group)
        parts.append((True, text[last:start], "\n\n"))
        parts += split_inline(text[start:end])
        last = end
    parts.append((True, text[last:], "\n\n"))
    return [p for p in parts if p[1]]


def language_of(path: Path) -> str:
    """Tell the language a file is written in from its name (`x.pt-BR.md`, `es-419.toml`...).

    Args:
        path: The file. It is not opened.

    Returns:
        A key of `LANGUAGES`.

    Raises:
        ValueError: The name carries no language this check knows.
    """
    found = [lang for lang in LANGUAGES if lang in path.name]
    if len(found) != 1:
        raise ValueError(f"{path}: cannot tell its language ({', '.join(LANGUAGES)})")
    return found[0]


def check(url: str, parts: list[Part], language: str) -> list[dict]:
    """Sends a text to LanguageTool.

    Args:
        url: The server's base URL.
        parts: The text as chunks.
        language: LanguageTool's code for the text's language.

    Returns:
        LanguageTool's matches, with offsets in UTF-16 units into the whole text.

    Raises:
        urllib.error.URLError: The server cannot be reached.
    """
    annotation = [
        {"markup": chunk, "interpretAs": reads} if is_markup else {"text": chunk}
        for is_markup, chunk, reads in parts
    ]
    body = urllib.parse.urlencode(
        {"language": language, "data": json.dumps({"annotation": annotation})}
    ).encode()
    with urllib.request.urlopen(f"{url}/v2/check", body, timeout=120) as response:
        return json.load(response)["matches"]


def allowed(match: dict, flagged: str, config: dict, words: set[str]) -> bool:
    """Tells whether a match is allowed by the configuration.

    Args:
        match: A LanguageTool match.
        flagged: The text it flags.
        config: The section of `text_check.toml` for the text's language.
        words: Words that are never misspellings here.

    Returns:
        True when the match is not an error for this project.
    """
    rule = match["rule"]["id"]
    if rule in config.get("disabled", {}).get("rules", []):
        return True
    if match["rule"].get("issueType") == "misspelling" or "SPELL" in rule or "MORFOLOGIK" in rule:
        tokens = WORD.findall(flagged)
        if tokens and all(t in words for t in tokens):
            return True
    return any(
        flagged == item["text"] and item.get("rule", rule) == rule
        for item in config.get("ignore", [])
    )


def main() -> int:
    """Checks every pt-BR and es-419 doc and prints the errors.

    Returns:
        0 when there are none, 1 otherwise.
    """
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    default_url = os.environ.get("LANGUAGETOOL_URL", "http://127.0.0.1:8081")
    parser.add_argument("--url", default=default_url)
    parser.add_argument("paths", nargs="*", type=Path, help="only these files")
    args = parser.parse_args()

    config = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
    shared = set(config.get("allow", {}).get("words", []))
    files = args.paths or sorted(
        {path for _, patterns in LANGUAGES.values() for p in patterns for path in ROOT.glob(p)}
    )
    errors = 0
    for path in files:
        path = path.resolve()
        rel = path.relative_to(ROOT)
        lang = language_of(path)
        section = config.get(lang, {})
        words = shared | set(section.get("allow", {}).get("words", []))
        text = path.read_text(encoding="utf-8")
        parts = split_toml(text) if path.suffix == ".toml" else split_markdown(text)
        whole = "".join(chunk for _, chunk, _ in parts)
        utf16 = whole.encode("utf-16-le")  # LanguageTool counts offsets in UTF-16 units
        for match in check(args.url, parts, LANGUAGES[lang][0]):
            start, end = 2 * match["offset"], 2 * (match["offset"] + match["length"])
            flagged = utf16[start:end].decode("utf-16-le")
            if allowed(match, flagged, section, words):
                continue
            errors += 1
            line = 1 + utf16[:start].decode("utf-16-le").count("\n")
            fixes = ", ".join(r["value"] for r in match["replacements"][:3])
            print(f"{rel}:{line}: {match['rule']['id']} '{flagged}': {match['message']}")
            if fixes:
                print(f"    suggestion: {fixes}")
    print(f"{errors} error(s) in {len(files)} file(s)" if errors else "No text errors.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
