from __future__ import annotations

import re
from dataclasses import dataclass

from models.schemas import ContextChunk, DocumentSection, ExtractedProduct, ExtractedTable, LogicalBlock


PRODUCT_KEYWORDS = {
    "serveur",
    "switch",
    "routeur",
    "pare-feu",
    "firewall",
    "imprimante",
    "scanner",
    "ordinateur",
    "poste de travail",
    "pc",
    "portable",
    "laptop",
    "onduleur",
    "baie",
    "rack",
    "stockage",
    "nas",
    "san",
    "caméra",
    "camera",
    "borne wifi",
    "access point",
    "wifi",
    "téléphone",
    "telephone",
    "projecteur",
    "équipement",
    "equipement",
    "lot",
}

GENERIC_NON_PRODUCT_TITLES = {
    "document",
    "introduction",
    "objet",
    "présentation",
    "presentation",
    "contexte",
    "conditions",
    "conditions générales",
    "conditions generales",
    "spécifications techniques",
    "specifications techniques",
    "cahier des charges",
    "bordereau",
    "soumission",
    "méthodologie",
    "methodologie",
}

PRODUCT_INTRO_PATTERNS = [
    r"\blot\s+\d+\s*[:\-]?\s*(.+)$",
    r"\bproduit\s*[:\-]?\s*(.+)$",
    r"\béquipement\s*[:\-]?\s*(.+)$",
    r"\barticle\s+\d+\s*[:\-]?\s*(.+)$",
]

PRODUCT_SECTION_HINTS = [
    r"^\d+(?:\.\d+)*\s+(.+)$",
    r"^(?:lot|article)\s+\d+\s*[:\-]?\s*(.+)$",
]

REQUIREMENT_HINTS = (
    "minimum",
    "maximale",
    "maximal",
    "minimale",
    "doit",
    "doivent",
    "supérieur",
    "inférieur",
    "égal",
    "egale",
    ">= ",
    "<= ",
)

TABLE_HEADER_PRODUCT_HINTS = {
    "produit",
    "designation",
    "désignation",
    "article",
    "equipement",
    "équipement",
    "lot",
}


@dataclass(slots=True)
class ProductCandidate:
    name: str
    source_section_id: str | None
    page_start: int
    page_end: int
    score: int
    source_type: str


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _normalize_key(text: str) -> str:
    text = _normalize_text(text).lower()
    text = text.replace("é", "e").replace("è", "e").replace("ê", "e")
    text = text.replace("à", "a").replace("ù", "u").replace("ô", "o")
    text = re.sub(r"[^\w\s\-]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _contains_product_keyword(text: str) -> bool:
    normalized = _normalize_key(text)
    return any(keyword in normalized for keyword in PRODUCT_KEYWORDS)


def _contains_requirement_hint(text: str) -> bool:
    normalized = _normalize_key(text)
    return any(hint in normalized for hint in REQUIREMENT_HINTS)


def _clean_product_name(text: str) -> str:
    cleaned = _normalize_text(text)

    for pattern in PRODUCT_INTRO_PATTERNS:
        match = re.search(pattern, cleaned, flags=re.IGNORECASE)
        if match:
            cleaned = match.group(1).strip()
            break

    for pattern in PRODUCT_SECTION_HINTS:
        match = re.search(pattern, cleaned, flags=re.IGNORECASE)
        if match:
            cleaned = match.group(1).strip()

    cleaned = re.sub(r"^(?:-|\*|•)\s*", "", cleaned)
    cleaned = re.sub(r"\b(?:caractéristiques?|specifications?|spécifications?)\b.*$", "", cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.strip(" -:;,.")

    return cleaned


def _is_generic_non_product(text: str) -> bool:
    key = _normalize_key(text)
    return key in GENERIC_NON_PRODUCT_TITLES


def _looks_like_product_name(text: str) -> bool:
    cleaned = _clean_product_name(text)
    normalized = _normalize_text(cleaned)

    if not normalized:
        return False

    if len(normalized) < 3 or len(normalized) > 120:
        return False

    if _is_generic_non_product(normalized):
        return False

    if _contains_requirement_hint(normalized):
        return False

    return _contains_product_keyword(normalized)


def _score_section(section: DocumentSection) -> int:
    title = _normalize_text(section.title)
    if not title:
        return 0

    score = 0

    if _contains_product_keyword(title):
        score += 4

    if not _is_generic_non_product(title):
        score += 1

    if len(title) <= 80:
        score += 1

    if re.search(r"\blot\s+\d+\b", title, flags=re.IGNORECASE):
        score += 2

    if _contains_requirement_hint(title):
        score -= 3

    return score


def _score_block(block: LogicalBlock) -> int:
    text = _normalize_text(block.text)
    if not text:
        return 0

    score = 0

    if _contains_product_keyword(text):
        score += 4

    if len(text) <= 120:
        score += 2

    if block.block_type == "list_item":
        score += 1

    if _contains_requirement_hint(text):
        score -= 3

    if ":" in text and len(text) > 100:
        score -= 1

    return score


def _score_chunk(chunk: ContextChunk) -> int:
    text = _normalize_text(chunk.text[:250])
    score = 0

    if _contains_product_keyword(text):
        score += 3

    section_title = chunk.context.get("section_title")
    if isinstance(section_title, str) and _contains_product_keyword(section_title):
        score += 2

    if _contains_requirement_hint(text):
        score -= 2

    return score


def _find_section_page_range(
    section_id: str | None,
    sections: list[DocumentSection],
) -> tuple[int, int]:
    for section in sections:
        if section.section_id == section_id:
            return section.page_start, section.page_end
    return 1, 1


def _candidate_from_section(section: DocumentSection) -> ProductCandidate | None:
    score = _score_section(section)
    if score < 4:
        return None

    name = _clean_product_name(section.title)
    if not _looks_like_product_name(name):
        return None

    return ProductCandidate(
        name=name,
        source_section_id=section.section_id,
        page_start=section.page_start,
        page_end=section.page_end,
        score=score,
        source_type="section",
    )


def _candidate_from_block(block: LogicalBlock) -> ProductCandidate | None:
    score = _score_block(block)
    if score < 4:
        return None

    name = _clean_product_name(block.text)
    if not _looks_like_product_name(name):
        return None

    return ProductCandidate(
        name=name,
        source_section_id=block.section_id,
        page_start=block.page_start,
        page_end=block.page_end,
        score=score,
        source_type="block",
    )


def _candidate_from_chunk(
    chunk: ContextChunk,
    sections: list[DocumentSection],
) -> ProductCandidate | None:
    score = _score_chunk(chunk)
    if score < 4:
        return None

    section_title = chunk.context.get("section_title")
    raw_name = section_title if isinstance(section_title, str) and section_title else chunk.text[:120]
    name = _clean_product_name(raw_name)

    if not _looks_like_product_name(name):
        return None

    page_start, page_end = _find_section_page_range(chunk.section_id, sections)

    return ProductCandidate(
        name=name,
        source_section_id=chunk.section_id,
        page_start=page_start,
        page_end=page_end,
        score=score,
        source_type="chunk",
    )


def _candidate_from_table(table: ExtractedTable) -> list[ProductCandidate]:
    candidates: list[ProductCandidate] = []

    if not table.headers:
        return candidates

    normalized_headers = [_normalize_key(header) for header in table.headers]

    target_index = None
    for index, header in enumerate(normalized_headers):
        if header in TABLE_HEADER_PRODUCT_HINTS:
            target_index = index
            break

    if target_index is None:
        return candidates

    for row in table.rows:
        if target_index >= len(row):
            continue

        raw_name = _clean_product_name(row[target_index])
        if not _looks_like_product_name(raw_name):
            continue

        candidates.append(
            ProductCandidate(
                name=raw_name,
                source_section_id=table.section_id,
                page_start=table.page_start,
                page_end=table.page_end,
                score=5,
                source_type="table",
            )
        )

    return candidates


def _merge_similar_candidates(candidates: list[ProductCandidate]) -> list[ProductCandidate]:
    if not candidates:
        return []

    sorted_candidates = sorted(
        candidates,
        key=lambda item: (-item.score, len(item.name), item.page_start),
    )

    merged: list[ProductCandidate] = []
    seen_keys: set[str] = set()

    for candidate in sorted_candidates:
        key = _normalize_key(candidate.name)

        if not key:
            continue

        duplicate = False
        for existing_key in seen_keys:
            if key == existing_key:
                duplicate = True
                break

            if key in existing_key or existing_key in key:
                duplicate = True
                break

        if duplicate:
            continue

        seen_keys.add(key)
        merged.append(candidate)

    return merged


def extract_products(
    sections: list[DocumentSection],
    logical_blocks: list[LogicalBlock],
    chunks: list[ContextChunk],
    tables: list[ExtractedTable] | None = None,
) -> list[ExtractedProduct]:
    """
    Extract product candidates from sections, blocks, chunks, and tables.

    This is a stronger production-oriented heuristic version:
    - score-based filtering
    - basic false-positive reduction
    - simple variant merging
    - optional table support
    """
    candidates: list[ProductCandidate] = []

    for section in sections:
        candidate = _candidate_from_section(section)
        if candidate is not None:
            candidates.append(candidate)

    for block in logical_blocks:
        candidate = _candidate_from_block(block)
        if candidate is not None:
            candidates.append(candidate)

    for chunk in chunks:
        candidate = _candidate_from_chunk(chunk, sections)
        if candidate is not None:
            candidates.append(candidate)

    if tables:
        for table in tables:
            candidates.extend(_candidate_from_table(table))

    merged_candidates = _merge_similar_candidates(candidates)

    return [
        ExtractedProduct(
            name=candidate.name,
            source_section_id=candidate.source_section_id,
            page_start=candidate.page_start,
            page_end=candidate.page_end,
            requirements=[],
        )
        for candidate in merged_candidates
    ]