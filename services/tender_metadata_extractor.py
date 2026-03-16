from __future__ import annotations

import re

from models.schemas import ContextChunk, PageContent, TenderMetadata


CODE_PATTERNS = [
    r"appel\s+d['’]offres?\s*(?:n[°o]|num[eé]ro)?\s*[:\-]?\s*([A-Z0-9\-/_.]+)",
    r"\bao\s*(?:n[°o]|num[eé]ro)?\s*[:\-]?\s*([A-Z0-9\-/_.]+)",
    r"\br[ée]f[ée]rence\s*[:\-]?\s*([A-Z0-9\-/_.]+)",
    r"\bn[°o]\s*[:\-]?\s*([A-Z0-9\-/_.]+)",
]


def _normalize_text(text: str) -> str:
    """
    Normalize text for metadata extraction.
    """
    return re.sub(r"\s+", " ", text or "").strip()


def _extract_code_from_text(text: str) -> str | None:
    """
    Extract tender code from a text using configured regex patterns.
    """
    normalized_text = _normalize_text(text)

    if not normalized_text:
        return None

    for pattern in CODE_PATTERNS:
        match = re.search(pattern, normalized_text, flags=re.IGNORECASE)
        if match:
            code = match.group(1).strip(" .;,:-")
            if code:
                return code

    return None


def _looks_like_designation(line: str) -> bool:
    """
    Determine whether a line looks like a tender designation.
    """
    normalized_line = _normalize_text(line)

    if not normalized_line:
        return False

    if len(normalized_line) < 15:
        return False

    excluded_prefixes = (
        "royaume du maroc",
        "ministere",
        "ministère",
        "appel d'offres",
        "appel d’offres",
        "ao ",
        "n°",
        "no ",
        "référence",
        "reference",
    )

    lower_line = normalized_line.lower()

    if lower_line.startswith(excluded_prefixes):
        return False

    return True


def _extract_designation_from_lines(lines: list[str]) -> str | None:
    """
    Extract a probable tender designation from candidate lines.
    """
    candidates: list[str] = []

    for line in lines:
        normalized_line = _normalize_text(line)
        if _looks_like_designation(normalized_line):
            candidates.append(normalized_line)

    if not candidates:
        return None

    candidates.sort(key=len, reverse=True)
    return candidates[0]


def _collect_candidate_lines_from_pages(
    pages: list[PageContent],
    max_pages: int = 2,
    max_lines_per_page: int = 20,
) -> list[str]:
    """
    Collect candidate lines from the beginning of the document.
    """
    candidate_lines: list[str] = []

    for page in pages[:max_pages]:
        lines = [line.strip() for line in page.text.splitlines() if line.strip()]
        candidate_lines.extend(lines[:max_lines_per_page])

    return candidate_lines


def _collect_candidate_text_for_code(
    pages: list[PageContent],
    chunks: list[ContextChunk] | None = None,
) -> list[str]:
    """
    Collect candidate text zones where the tender code is likely to appear.
    """
    candidates: list[str] = []

    for page in pages[:2]:
        if page.text.strip():
            candidates.append(page.text)

    if chunks:
        for chunk in chunks[:3]:
            if chunk.text.strip():
                candidates.append(chunk.text)

    return candidates


def extract_tender_metadata(
    pages: list[PageContent],
    chunks: list[ContextChunk] | None = None,
) -> TenderMetadata:
    """
    Extract tender metadata (code and designation) from document content.

    Strategy:
    - search tender code in the first pages and early chunks
    - search designation in the first visible lines of the document
    """
    if not pages:
        return TenderMetadata(code=None, designation=None)

    code: str | None = None
    designation: str | None = None

    candidate_texts = _collect_candidate_text_for_code(pages=pages, chunks=chunks)

    for candidate_text in candidate_texts:
        code = _extract_code_from_text(candidate_text)
        if code:
            break

    candidate_lines = _collect_candidate_lines_from_pages(pages=pages)
    designation = _extract_designation_from_lines(candidate_lines)

    return TenderMetadata(
        code=code,
        designation=designation,
    )