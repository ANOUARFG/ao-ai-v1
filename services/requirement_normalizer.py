from __future__ import annotations

import re
from copy import deepcopy

from models.schemas import ExtractedProduct, ExtractedRequirement


REQUIREMENT_NAME_ALIASES = {
    "ram": "RAM",
    "memoire ram": "RAM",
    "mémoire ram": "RAM",
    "memoire vive": "RAM",
    "mémoire vive": "RAM",
    "cpu": "CPU",
    "processeur": "CPU",
    "processor": "CPU",
    "stockage": "STORAGE",
    "capacite de stockage": "STORAGE",
    "capacité de stockage": "STORAGE",
    "disque": "STORAGE",
    "ssd": "STORAGE",
    "hdd": "STORAGE",
    "frequence cpu": "CPU_FREQUENCY",
    "fréquence cpu": "CPU_FREQUENCY",
    "vitesse processeur": "CPU_FREQUENCY",
    "nombre de ports": "PORT_COUNT",
    "ports": "PORT_COUNT",
    "alimentation": "POWER_SUPPLY",
    "compatibilite": "COMPATIBILITY",
    "compatibilité": "COMPATIBILITY",
    "format": "FORM_FACTOR",
    "dimensions": "DIMENSIONS",
    "poids": "WEIGHT",
}


OPERATOR_ALIASES = {
    "=>": ">=",
    "=<": "<=",
    "==": "=",
}


UNIT_ALIASES = {
    "go": "GB",
    "gb": "GB",
    "mo": "MB",
    "mb": "MB",
    "to": "TB",
    "tb": "TB",
    "ghz": "GHz",
    "mhz": "MHz",
    "cores": "cores",
    "core": "cores",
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


def _normalize_requirement_name(name: str) -> str:
    """
    Normalize requirement name to a canonical business name when possible.
    """
    normalized_name = _normalize_key(name)

    if normalized_name in REQUIREMENT_NAME_ALIASES:
        return REQUIREMENT_NAME_ALIASES[normalized_name]

    return _normalize_text(name)


def _normalize_operator(operator: str) -> str:
    """
    Normalize operator to a canonical supported value.
    """
    normalized_operator = _normalize_text(operator)

    if normalized_operator in OPERATOR_ALIASES:
        return OPERATOR_ALIASES[normalized_operator]

    if normalized_operator in {">=", "<=", ">", "<", "="}:
        return normalized_operator

    return "="


def _normalize_numeric_unit_spacing(value: str) -> str:
    """
    Normalize spacing between numeric values and units.
    Example:
    - 64Go -> 64 Go
    - 3.2GHz -> 3.2 GHz
    """
    return re.sub(r"(\d)([A-Za-z])", r"\1 \2", value)


def _normalize_units(value: str) -> str:
    """
    Normalize common units to canonical forms.
    """
    text = _normalize_numeric_unit_spacing(_normalize_text(value))

    parts = text.split()
    normalized_parts: list[str] = []

    for part in parts:
        key = _normalize_key(part)
        normalized_parts.append(UNIT_ALIASES.get(key, part))

    return " ".join(normalized_parts).strip()


def _normalize_value(value: str) -> str:
    """
    Normalize extracted requirement value.
    """
    normalized_value = _normalize_units(value)
    normalized_value = normalized_value.replace(",", ".")
    normalized_value = re.sub(r"\s+", " ", normalized_value).strip()
    return normalized_value


def _normalize_requirement(
    requirement: ExtractedRequirement,
) -> ExtractedRequirement:
    """
    Normalize a single requirement object.
    """
    normalized_requirement = deepcopy(requirement)

    normalized_requirement.name = _normalize_requirement_name(requirement.name)
    normalized_requirement.operator = _normalize_operator(requirement.operator)
    normalized_requirement.value = _normalize_value(requirement.value)

    if normalized_requirement.source.text:
        normalized_requirement.source.text = _normalize_text(
            normalized_requirement.source.text
        )

    return normalized_requirement


def _deduplicate_requirements(
    requirements: list[ExtractedRequirement],
) -> list[ExtractedRequirement]:
    """
    Deduplicate normalized requirements by (name, operator, value, source pages).
    """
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


def normalize_requirements(
    products: list[ExtractedProduct],
) -> list[ExtractedProduct]:
    """
    Normalize all extracted requirements attached to products.
    """
    normalized_products = [deepcopy(product) for product in products]

    for product in normalized_products:
        normalized_requirements = [
            _normalize_requirement(requirement)
            for requirement in product.requirements
        ]
        product.requirements = _deduplicate_requirements(normalized_requirements)

    return normalized_products