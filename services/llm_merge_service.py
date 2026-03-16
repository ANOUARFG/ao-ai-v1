from __future__ import annotations

import re
from copy import deepcopy

from models.schemas import ExtractedProduct, ExtractedRequirement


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


def _value_precision_score(value: str) -> int:
    """
    Estimate how precise a value is.

    Higher score means more precise.
    """
    normalized = _normalize_text(value)

    if not normalized:
        return 0

    score = 0

    if re.search(r"\d", normalized):
        score += 2

    if re.search(r"\b(GB|TB|MB|GHz|MHz|cores?)\b", normalized, flags=re.IGNORECASE):
        score += 2

    if len(normalized) > 8:
        score += 1

    return score


def _source_quality_score(requirement: ExtractedRequirement) -> int:
    """
    Estimate the quality of requirement traceability.
    """
    score = 0

    if requirement.source.block_id:
        score += 2

    if requirement.source.table_id:
        score += 2

    if requirement.source.section_id:
        score += 1

    if requirement.source.text:
        score += 1

    return score


def _requirement_similarity_key(
    requirement: ExtractedRequirement,
) -> tuple[str, str]:
    """
    Build a similarity key based on normalized name and operator.
    """
    return (
        _normalize_key(requirement.name),
        _normalize_text(requirement.operator),
    )


def _same_requirement_family(
    left: ExtractedRequirement,
    right: ExtractedRequirement,
) -> bool:
    """
    Determine whether two requirements belong to the same logical family.
    """
    return _requirement_similarity_key(left) == _requirement_similarity_key(right)


def _prefer_requirement(
    heuristic_requirement: ExtractedRequirement,
    llm_requirement: ExtractedRequirement,
) -> ExtractedRequirement:
    """
    Choose the best requirement between heuristic and LLM candidates.
    """
    heuristic_value_score = _value_precision_score(heuristic_requirement.value)
    llm_value_score = _value_precision_score(llm_requirement.value)

    if llm_value_score > heuristic_value_score:
        return deepcopy(llm_requirement)

    if heuristic_value_score > llm_value_score:
        return deepcopy(heuristic_requirement)

    heuristic_source_score = _source_quality_score(heuristic_requirement)
    llm_source_score = _source_quality_score(llm_requirement)

    if llm_source_score > heuristic_source_score:
        return deepcopy(llm_requirement)

    if heuristic_source_score > llm_source_score:
        return deepcopy(heuristic_requirement)

    heuristic_text_len = len(_normalize_text(heuristic_requirement.value))
    llm_text_len = len(_normalize_text(llm_requirement.value))

    if llm_text_len > heuristic_text_len:
        return deepcopy(llm_requirement)

    return deepcopy(heuristic_requirement)


def _deduplicate_requirements(
    requirements: list[ExtractedRequirement],
) -> list[ExtractedRequirement]:
    """
    Remove exact duplicates while preserving order.
    """
    unique: list[ExtractedRequirement] = []
    seen: set[tuple[str, str, str, int, int]] = set()

    for requirement in requirements:
        key = (
            _normalize_key(requirement.name),
            _normalize_text(requirement.operator),
            _normalize_key(requirement.value),
            requirement.source.page_start,
            requirement.source.page_end,
        )

        if key in seen:
            continue

        seen.add(key)
        unique.append(requirement)

    return unique


def merge_requirements(
    heuristic_requirements: list[ExtractedRequirement],
    llm_requirements: list[ExtractedRequirement],
) -> list[ExtractedRequirement]:
    """
    Merge heuristic and LLM requirements for a single product.
    """
    merged: list[ExtractedRequirement] = []
    used_llm_indexes: set[int] = set()

    for heuristic_requirement in heuristic_requirements:
        matched_index: int | None = None

        for index, llm_requirement in enumerate(llm_requirements):
            if index in used_llm_indexes:
                continue

            if _same_requirement_family(heuristic_requirement, llm_requirement):
                matched_index = index
                break

        if matched_index is None:
            merged.append(deepcopy(heuristic_requirement))
            continue

        used_llm_indexes.add(matched_index)
        merged.append(
            _prefer_requirement(
                heuristic_requirement=heuristic_requirement,
                llm_requirement=llm_requirements[matched_index],
            )
        )

    for index, llm_requirement in enumerate(llm_requirements):
        if index not in used_llm_indexes:
            merged.append(deepcopy(llm_requirement))

    return _deduplicate_requirements(merged)


def _find_matching_product(
    target_product: ExtractedProduct,
    candidates: list[ExtractedProduct],
) -> ExtractedProduct | None:
    """
    Find the best matching product by normalized name.
    """
    target_key = _normalize_key(target_product.name)

    for candidate in candidates:
        candidate_key = _normalize_key(candidate.name)

        if candidate_key == target_key:
            return candidate

        if candidate_key in target_key or target_key in candidate_key:
            return candidate

    return None


def merge_products(
    heuristic_products: list[ExtractedProduct],
    llm_products: list[ExtractedProduct],
) -> list[ExtractedProduct]:
    """
    Merge heuristic and LLM products and their attached requirements.
    """
    merged_products: list[ExtractedProduct] = []
    used_llm_product_keys: set[str] = set()

    for heuristic_product in heuristic_products:
        llm_product = _find_matching_product(heuristic_product, llm_products)

        if llm_product is None:
            merged_products.append(deepcopy(heuristic_product))
            continue

        used_llm_product_keys.add(_normalize_key(llm_product.name))

        merged_product = deepcopy(heuristic_product)
        merged_product.name = (
            llm_product.name
            if len(_normalize_text(llm_product.name)) > len(_normalize_text(heuristic_product.name))
            else heuristic_product.name
        )
        merged_product.requirements = merge_requirements(
            heuristic_requirements=heuristic_product.requirements,
            llm_requirements=llm_product.requirements,
        )

        merged_products.append(merged_product)

    for llm_product in llm_products:
        llm_key = _normalize_key(llm_product.name)
        if llm_key not in used_llm_product_keys:
            merged_products.append(deepcopy(llm_product))

    return merged_products