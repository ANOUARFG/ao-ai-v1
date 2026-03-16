from __future__ import annotations

import re

from lib.id_generator import next_id
from lib.text_cleaner import split_non_empty_lines
from models.schemas import DocumentSection, ExtractedTable, PageContent
from services.document_structure_builder import resolve_section_id


def looks_like_table_row(line: str) -> bool:
    """
    Determine whether a line looks like a table row.

    Supported heuristics:
    - contains pipe separators
    - contains tab separators
    - contains multiple aligned spaces
    """
    normalized_line = line.strip()

    if not normalized_line:
        return False

    if "|" in normalized_line:
        return True

    if "\t" in normalized_line:
        return True

    return bool(re.search(r"\s{2,}", normalized_line))


def split_row_into_cells(line: str) -> list[str]:
    """
    Split a table-like line into cells.

    Priority:
    1. pipe-separated rows
    2. tab-separated rows
    3. multi-space separated rows
    """
    normalized_line = line.strip()

    if "|" in normalized_line:
        cells = [cell.strip() for cell in normalized_line.split("|") if cell.strip()]
    elif "\t" in normalized_line:
        cells = [cell.strip() for cell in normalized_line.split("\t") if cell.strip()]
    else:
        cells = [cell.strip() for cell in re.split(r"\s{2,}", normalized_line) if cell.strip()]

    return cells


def create_table(
    page_number: int,
    section_id: str | None,
    headers: list[str],
) -> ExtractedTable:
    """
    Create a new extracted table.
    """
    return ExtractedTable(
        table_id=next_id("tbl"),
        section_id=section_id,
        page_start=page_number,
        page_end=page_number,
        headers=headers,
        rows=[],
    )


def is_valid_table_row(cells: list[str]) -> bool:
    """
    A valid table row should contain at least 2 cells.
    """
    return len(cells) >= 2


def extract_tables(
    pages: list[PageContent],
    sections: list[DocumentSection],
) -> list[ExtractedTable]:
    """
    Extract tables from document pages.

    Strategy:
    - scan document line by line
    - identify table-like rows
    - create a new table when a tabular sequence starts
    - append rows while the tabular sequence continues
    - close the table when normal text resumes
    """
    tables: list[ExtractedTable] = []
    current_table: ExtractedTable | None = None

    for page in pages:
        lines = split_non_empty_lines(page.text)
        section_id = resolve_section_id(page.page_number, sections)

        for line in lines:
            if looks_like_table_row(line):
                cells = split_row_into_cells(line)

                if not is_valid_table_row(cells):
                    continue

                if current_table is None:
                    current_table = create_table(
                        page_number=page.page_number,
                        section_id=section_id,
                        headers=cells,
                    )
                else:
                    current_table.rows.append(cells)
                    current_table.page_end = page.page_number
            else:
                if current_table is not None:
                    tables.append(current_table)
                    current_table = None

    if current_table is not None:
        tables.append(current_table)

    return tables