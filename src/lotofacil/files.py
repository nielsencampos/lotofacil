"""Write the files the project commits, all or nothing."""

from __future__ import annotations

import os
from pathlib import Path


def write_atomic(path: Path, text: str) -> None:
    """Write a UTF-8 text file so that a failure halfway never leaves it truncated.

    The text goes to a temporary file beside it (`<name>.tmp`) that is then renamed, so until the
    new file is complete the old one, if any, stays as it was.

    Args:
        path: File to write or replace. Its folder must exist.
        text: The whole content. Line ends are written as given.

    Raises:
        OSError: The file could not be written or renamed.
    """
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8", newline="")
    os.replace(temporary, path)
