from __future__ import annotations

import re

from core.constants import BULLET_PREFIXES
from lib.id_generator import next_id
from lib.text_cleaner import split_non_empty_lines
from models.schemas import DocumentSection, LogicalBlock, PageContent
from services.document_structure_builder import resolve_section_id


def detect_block_type(line: str) -> str:
    """
    Detect the logical type of a line.
    """
    stripped_line = line.strip()

    if not stripped_line:
        return "empty"

    if stripped_line.startswith(BULLET_PREFIXES):
        return "list_item"

    return "paragraph"


def looks_like_value_continuation(line: str) -> bool:
    """
    Detect whether a line looks like a continuation value rather than a new sentence.

    Examples:
    - 64 Go
    - 8 cores
    - SSD 2 To
    """
    normalized_line = line.strip()

    if not normalized_line:
        return False

    return bool(
        re.match(
            r"^[0-9]+([.,][0-9]+)?\s*([A-Za-z%]|Go|Mo|To|GB|TB|GHz|MHz|cores?)",
            normalized_line,
            re.IGNORECASE,
        )
    )


def should_merge_lines(previous_line: str, current_line: str) -> bool:
    """
    Decide whether current_line should be merged with previous_line.

    Main heuristics:
    - previous line ends with ':'
    - previous line ends with ','
    - previous line ends with an unfinished separator
    - current line starts with lowercase
    - current line looks like a value continuation
    """
    if not previous_line or not current_line:
        return False

    previous = previous_line.strip()
    current = current_line.strip()

    if not previous or not current:
        return False

    if previous.endswith(":"):
        return True

    if previous.endswith(","):
        return True

    if previous.endswith(("(", "/", "-")):
        return True

    if current[:1].islower():
        return True

    if looks_like_value_continuation(current):
        return True

    return False


def create_logical_block(
    line: str,
    page_number: int,
    section_id: str | None,
) -> LogicalBlock:
    """
    Create a new logical block from a line.
    """
    return LogicalBlock(
        block_id=next_id("blk"),
        section_id=section_id,
        page_start=page_number,
        page_end=page_number,
        block_type=detect_block_type(line),
        text=line.strip(),
    )


def build_logical_blocks(
    pages: list[PageContent],
    sections: list[DocumentSection],
) -> list[LogicalBlock]:
    """
    Build logical blocks from page content.

    Strategy:
    - iterate through all lines from all pages
    - assign each line to a section
    - merge lines when continuity is detected
    - preserve page_start and page_end
    """
    blocks: list[LogicalBlock] = []
    current_block: LogicalBlock | None = None
    previous_line = ""

    for page in pages:
        lines = split_non_empty_lines(page.text)

        for line in lines:
            section_id = resolve_section_id(page.page_number, sections)

            if current_block is None:
                current_block = create_logical_block(
                    line=line,
                    page_number=page.page_number,
                    section_id=section_id,
                )
                previous_line = line
                continue

            same_section = current_block.section_id == section_id
            merge_required = same_section and should_merge_lines(previous_line, line)

            if merge_required:
                current_block.text = f"{current_block.text} {line.strip()}".strip()
                current_block.page_end = page.page_number
            else:
                blocks.append(current_block)
                current_block = create_logical_block(
                    line=line,
                    page_number=page.page_number,
                    section_id=section_id,
                )

            previous_line = line

    if current_block is not None:
        blocks.append(current_block)

    return blocks