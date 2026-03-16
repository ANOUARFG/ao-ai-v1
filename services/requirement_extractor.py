from __future__ import annotations

import re
from copy import deepcopy

from models.schemas import (
    ExtractedProduct,
    ExtractedRequirement,
    ExtractedTable,
    LogicalBlock,
    RequirementSource,
)


OPERATOR_PATTERNS = [
    (r"\b(?:sup[eé]rieur(?:e)?\s+ou\s+[eé]gal(?:e)?\s+[àa]|>=)\b", ">="),
    (r"\b(?:inf[eé]rieur(?:e)?\s+ou\s+[eé]gal(?:e)?\s+[àa]|<=)\b", "<="),
    (r"\b(?:strictement\s+sup[eé]rieur(?:e)?|>)\b", ">"),
    (r"\b(?:strictement\s+inf[eé]rieur(?:e)?|<)\b", "<"),
    (r"\b(?:au\s+moins|minimale?|minimum)\b", ">="),
    (r"\b(?:au\s+plus|maximale?|maximum)\b", "<="),
    (r"\b(?:[eé]gal(?:e)?\s+[àa]|=)\b", "="),
]

REQUIREMENT_SPLIT_PATTERNS = [
    r"^\s*(?P<name>[A-Za-zÀ-ÿ0-9\s\-/()]+?)\s*[:\-]\s*(?P<value>.+?)\s*$",
    r"^\s*(?P<name>[A-Za-zÀ-ÿ0-9\s\-/()]+?)\s*(?P<operator>>=|<=|=|>|<)\s*(?P<value>.+?)\s*$",
]

REQUIREMENT_NAME_BLACKLIST = {
    "objet",
    "introduction",
    "document",
    "conditions",
    "spécifications techniques",
    "specifications techniques",
}

TABLE_REQUIREMENT_HEADER_HINTS = {
    "caracteristique",
    "caractéristique",
    "exigence",
    "requirement",
    "specification",
    "spécification",
    "designation",
    "désignation",
    "parametre",
    "paramètre",
}

TABLE_VALUE_HEADER_HINTS = {
    "valeur",
    "value",
    "minimum",
    "maximum",
    "specification",
    "spécification",
    "exigence",
}


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _normalize_key(text: str) -> str:
    normalized = _normalize_text(text).lower()
    normalized = (
        normalized.replace("é", "e")
        .replace("è", "e")
        .replace("ê", "e")
        .replace("à", "a")
        .replace("ù", "u")
        .replace("ô", "o")
    )
    normalized = re.sub(r"[^\w\s\-]", "", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def _detect_operator(text: str) -> str:
    normalized = _normalize_text(text).lower()

    for pattern, operator in OPERATOR_PATTERNS:
        if re.search(pattern, normalized, flags=re.IGNORECASE):
            return operator

    return "="


def _clean_requirement_name(name: str) -> str:
    cleaned = _normalize_text(name)
    cleaned = cleaned.strip(" -:;,.")
    return cleaned


def _clean_requirement_value(value: str) -> str:
    cleaned = _normalize_text(value)
    cleaned = cleaned.strip(" -:;,.")
    return cleaned


def _looks_like_requirement_name(name: str) -> bool:
    normalized_name = _normalize_key(name)

    if not normalized_name:
        return False

    if len(normalized_name) < 2 or len(normalized_name) > 120:
        return False

    if normalized_name in REQUIREMENT_NAME_BLACKLIST:
        return False

    return True


def _extract_requirement_from_block_text(block_text: str) -> tuple[str, str, str] | None:
    text = _normalize_text(block_text)

    if not text:
        return None

    for pattern in REQUIREMENT_SPLIT_PATTERNS:
        match = re.match(pattern, text, flags=re.IGNORECASE)
        if not match:
            continue

        name = _clean_requirement_name(match.group("name"))
        value = _clean_requirement_value(match.group("value"))
        operator = match.groupdict().get("operator") or _detect_operator(text)

        if not _looks_like_requirement_name(name):
            return None

        if not value:
            return None

        return name, operator, value

    if ":" in text:
        left, right = text.split(":", 1)
        name = _clean_requirement_name(left)
        value = _clean_requirement_value(right)
        operator = _detect_operator(text)

        if _looks_like_requirement_name(name) and value:
            return name, operator, value

    return None


def _extract_requirement_from_block(
    block: LogicalBlock,
) -> ExtractedRequirement | None:
    extracted = _extract_requirement_from_block_text(block.text)
    if extracted is None:
        return None

    name, operator, value = extracted

    return ExtractedRequirement(
        name=name,
        operator=operator,
        value=value,
        source=RequirementSource(
            block_id=block.block_id,
            table_id=None,
            section_id=block.section_id,
            page_start=block.page_start,
            page_end=block.page_end,
            text=block.text,
        ),
    )


def _resolve_table_column_indexes(headers: list[str]) -> tuple[int | None, int | None]:
    normalized_headers = [_normalize_key(header) for header in headers]

    requirement_index: int | None = None
    value_index: int | None = None

    for index, header in enumerate(normalized_headers):
        if requirement_index is None and header in TABLE_REQUIREMENT_HEADER_HINTS:
            requirement_index = index

        if value_index is None and header in TABLE_VALUE_HEADER_HINTS:
            value_index = index

    if requirement_index is None and len(headers) >= 2:
        requirement_index = 0

    if value_index is None and len(headers) >= 2:
        value_index = 1

    return requirement_index, value_index


def _extract_requirements_from_table(
    table: ExtractedTable,
) -> list[ExtractedRequirement]:
    requirements: list[ExtractedRequirement] = []

    if not table.headers or not table.rows:
        return requirements

    requirement_index, value_index = _resolve_table_column_indexes(table.headers)

    if requirement_index is None or value_index is None:
        return requirements

    for row in table.rows:
        if requirement_index >= len(row) or value_index >= len(row):
            continue

        raw_name = _clean_requirement_name(row[requirement_index])
        raw_value = _clean_requirement_value(row[value_index])

        if not _looks_like_requirement_name(raw_name):
            continue

        if not raw_value:
            continue

        operator = _detect_operator(raw_value)

        requirements.append(
            ExtractedRequirement(
                name=raw_name,
                operator=operator,
                value=raw_value,
                source=RequirementSource(
                    block_id=None,
                    table_id=table.table_id,
                    section_id=table.section_id,
                    page_start=table.page_start,
                    page_end=table.page_end,
                    text=" | ".join(row),
                ),
            )
        )

    return requirements


def _pages_overlap(
    start_a: int,
    end_a: int,
    start_b: int,
    end_b: int,
) -> bool:
    return max(start_a, start_b) <= min(end_a, end_b)


def _page_distance(
    start_a: int,
    end_a: int,
    start_b: int,
    end_b: int,
) -> int:
    if _pages_overlap(start_a, end_a, start_b, end_b):
        return 0

    if end_a < start_b:
        return start_b - end_a

    return start_a - end_b


def _find_best_product_index_for_requirement(
    requirement: ExtractedRequirement,
    products: list[ExtractedProduct],
) -> int | None:
    if not products:
        return None

    req_section_id = requirement.source.section_id
    req_start = requirement.source.page_start
    req_end = requirement.source.page_end

    best_index: int | None = None
    best_score: tuple[int, int] | None = None

    for index, product in enumerate(products):
        same_section_score = 1 if product.source_section_id == req_section_id and req_section_id is not None else 0
        distance_score = _page_distance(
            req_start,
            req_end,
            product.page_start,
            product.page_end,
        )

        score = (-same_section_score, distance_score)

        if best_score is None or score < best_score:
            best_score = score
            best_index = index

    return best_index


def _deduplicate_requirements(
    requirements: list[ExtractedRequirement],
) -> list[ExtractedRequirement]:
    unique_requirements: list[ExtractedRequirement] = []
    seen: set[tuple[str, str, str, int, int]] = set()

    for requirement in requirements:
        key = (
            _normalize_key(requirement.name),
            requirement.operator,
            _normalize_key(requirement.value),
            requirement.source.page_start,
            requirement.source.page_end,
        )

        if key in seen:
            continue

        seen.add(key)
        unique_requirements.append(requirement)

    return unique_requirements


def extract_requirements(
    products: list[ExtractedProduct],
    logical_blocks: list[LogicalBlock],
    tables: list[ExtractedTable] | None = None,
) -> list[ExtractedProduct]:
    """
    Extract requirements from logical blocks and tables, then attach them
    to the most relevant product candidate.
    """
    if not products:
        return []

    enriched_products = [deepcopy(product) for product in products]

    extracted_requirements: list[ExtractedRequirement] = []

    for block in logical_blocks:
        requirement = _extract_requirement_from_block(block)
        if requirement is not None:
            extracted_requirements.append(requirement)

    if tables:
        for table in tables:
            extracted_requirements.extend(_extract_requirements_from_table(table))

    extracted_requirements = _deduplicate_requirements(extracted_requirements)

    for requirement in extracted_requirements:
        product_index = _find_best_product_index_for_requirement(requirement, enriched_products)
        if product_index is None:
            continue

        enriched_products[product_index].requirements.append(requirement)

    for index, product in enumerate(enriched_products):
        enriched_products[index].requirements = _deduplicate_requirements(product.requirements)

    return enriched_products