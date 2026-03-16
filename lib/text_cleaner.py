from __future__ import annotations

import re


def clean_text(text: str) -> str:
    if not text:
        return ""

    cleaned = text.replace("\xa0", " ")
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

    return cleaned.strip()


def normalize_line(line: str) -> str:
    return re.sub(r"[ \t]+", " ", line).strip()


def split_non_empty_lines(text: str) -> list[str]:
    return [normalize_line(line) for line in text.split("\n") if normalize_line(line)]