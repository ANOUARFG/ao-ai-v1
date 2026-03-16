from __future__ import annotations

import re

from core.constants import DEFAULT_SECTION_TITLE, SECTION_PATTERNS
from core.exceptions import DocumentStructureError
from lib.id_generator import next_id
from lib.text_cleaner import split_non_empty_lines
from models.schemas import DocumentSection, PageContent


def is_section_title(line: str) -> bool:
    """
    Determine whether a line is likely to be a section title.

    Detection is based on configured regex patterns and simple heuristics.
    """
    normalized_line = line.strip()

    if not normalized_line:
        return False

    return any(re.match(pattern, normalized_line) for pattern in SECTION_PATTERNS)


def create_section(
    title: str,
    page_number: int,
    parent_section_id: str | None = None,
) -> DocumentSection:
    """
    Create a new document section object.
    """
    return DocumentSection(
        section_id=next_id("sec"),
        title=title[:255].strip(),
        page_start=page_number,
        page_end=page_number,
        parent_section_id=parent_section_id,
    )


def build_document_sections(pages: list[PageContent]) -> list[DocumentSection]:
    """
    Build document sections from page content.

    Strategy:
    - iterate through all pages
    - inspect each non-empty line
    - detect section title candidates
    - create/update section ranges
    - fallback to a default root section if nothing is detected
    """
    if not pages:
        raise DocumentStructureError("Cannot build sections from an empty pages list")

    sections: list[DocumentSection] = []
    current_section: DocumentSection | None = None

    for page in pages:
        lines = split_non_empty_lines(page.text)

        for line in lines:
            if is_section_title(line):
                if current_section is not None:
                    current_section.page_end = page.page_number

                current_section = create_section(
                    title=line,
                    page_number=page.page_number,
                )
                sections.append(current_section)

        if current_section is not None:
            current_section.page_end = page.page_number

    if not sections:
        sections.append(
            create_section(
                title=DEFAULT_SECTION_TITLE,
                page_number=pages[0].page_number,
            )
        )
        sections[0].page_end = pages[-1].page_number

    return sections


def resolve_section_id(
    page_number: int,
    sections: list[DocumentSection],
) -> str | None:
    """
    Return the section_id associated with a given page number.
    """
    for section in sections:
        if section.page_start <= page_number <= section.page_end:
            return section.section_id

    return None


def resolve_section(
    page_number: int,
    sections: list[DocumentSection],
) -> DocumentSection | None:
    """
    Return the full section object associated with a given page number.
    """
    for section in sections:
        if section.page_start <= page_number <= section.page_end:
            return section

    return None