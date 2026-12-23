"""Numbers, money and dates written the way each language's readers expect.

Brazilian Portuguese: 1.234,56, R$ 1.234,56 and dd/mm/aaaa. Latin American Spanish, as the CLDR
has it for es-419: 1,234.56, R$ 1,234.56 and dd/mm/aaaa. English: 1,234.56, R$ 1,234.56 and
yyyy-mm-dd. Done by hand rather than with the locale module, so the output never depends on the
locales installed on the machine.

`lang` is one of the keys of SEPARATORS in every function.
"""

from __future__ import annotations

from datetime import date

SEPARATORS = {"pt-BR": (".", ","), "es-419": (",", "."), "en": (",", ".")}  # thousands, decimal
DAY_FIRST = {"pt-BR", "es-419"}  # dd/mm/yyyy; English uses ISO 8601


def number(value: float, lang: str, decimals: int = 0) -> str:
    """Write a number with the language's thousands and decimal separators.

    Args:
        value: The number.
        lang: `en`, `pt-BR` or `es-419`.
        decimals: Decimal places to round to.

    Returns:
        The text, such as `1.234,5` in pt-BR.
    """
    thousands, decimal = SEPARATORS[lang]
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "\0").replace(".", decimal).replace("\0", thousands)


def money(value: float, lang: str, decimals: int = 2) -> str:
    """Write an amount in Brazilian reais.

    Args:
        value: The amount, BRL.
        lang: `en`, `pt-BR` or `es-419`.
        decimals: Decimal places to round to.

    Returns:
        The text, with the minus sign of a negative amount before the symbol: `-R$ 1.50`.
    """
    sign = "-" if value < 0 else ""
    return f"{sign}R$ {number(abs(value), lang, decimals)}"


def percent(value: float, lang: str, decimals: int = 1) -> str:
    """Write a percentage.

    Args:
        value: The percentage from 0 to 100, not a fraction of 1.
        lang: `en`, `pt-BR` or `es-419`.
        decimals: Decimal places to round to.

    Returns:
        The text, with no space before the sign: `43.5%`.
    """
    return f"{number(value, lang, decimals)}%"


def day(value: date, lang: str) -> str:
    """Write a date: dd/mm/yyyy in Portuguese and Spanish, yyyy-mm-dd in English."""
    return value.strftime("%d/%m/%Y") if lang in DAY_FIRST else value.isoformat()


def p_value(value: float, lang: str) -> str:
    """Write a p-value with the precision a reader needs.

    Args:
        value: The p-value (0-1).
        lang: `en`, `pt-BR` or `es-419`.

    Returns:
        The text with three decimals, or "< 0.001" below that. The "<" is not escaped for HTML.
    """
    if value < 0.001:
        return f"< {number(0.001, lang, 3)}"
    return number(value, lang, 3)
