from __future__ import annotations

from pathlib import Path

from core.constants import SUPPORTED_EXTENSIONS
from core.exceptions import UnsupportedFileTypeError


def detect_file_type(file_path: str) -> str:
    return Path(file_path).suffix.lower().lstrip(".")


def validate_file_type(file_type: str) -> None:
    if file_type not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFileTypeError(
            f"Unsupported file type: {file_type}. "
            f"Supported types: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )