"""Numbers, money and dates written the way each language's readers expect.

Brazilian Portuguese: 1.234,56, R$ 1.234,56 and dd/mm/aaaa. English: 1,234.56, R$ 1,234.56 and
yyyy-mm-dd. Done by hand rather than with the locale module, so the output never depends on the
locales installed on the machine.
"""

from __future__ import annotations

from datetime import date

SEPARATORS = {"pt-BR": (".", ","), "en": (",", ".")}  # thousands, decimal


def number(value: float, lang: str, decimals: int = 0) -> str:
    thousands, decimal = SEPARATORS[lang]
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "\0").replace(".", decimal).replace("\0", thousands)


def money(value: float, lang: str, decimals: int = 2) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}R$ {number(abs(value), lang, decimals)}"


def percent(value: float, lang: str, decimals: int = 1) -> str:
    return f"{number(value, lang, decimals)}%"


def day(value: date, lang: str) -> str:
    return value.strftime("%d/%m/%Y") if lang == "pt-BR" else value.isoformat()


def p_value(value: float, lang: str) -> str:
    """A p-value with the precision a reader needs: below 0.001 it is just "< 0.001"."""
    if value < 0.001:
        return f"< {number(0.001, lang, 3)}"
    return number(value, lang, 3)
