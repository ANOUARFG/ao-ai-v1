from __future__ import annotations

from typing import Any

from models.schemas import (
    ContextChunk,
    ExtractedProduct,
    ExtractedRequirement,
    ExtractedTable,
    RequirementSource,
    TenderMetadata,
)
from services.llm_client import LLMClient
from services.llm_response_parser import (
    parse_llm_json_response,
    validate_requirements_payload,
    validate_tender_metadata_payload,
)
from services.prompt_builder import (
    build_product_requirements_prompt,
    build_table_requirements_prompt,
    build_tender_metadata_prompt,
)


class LLMExtractionServiceError(Exception):
    """Base exception for LLM extraction service errors."""


def _resolve_requirement_source(
    source_type: str,
    source_ref: str,
    product: ExtractedProduct,
    chunks: list[ContextChunk],
    tables: list[ExtractedTable] | None = None,
) -> RequirementSource:
    """
    Resolve requirement source metadata from source_type/source_ref returned by LLM.
    """
    normalized_source_type = (source_type or "").strip().lower()
    normalized_source_ref = (source_ref or "").strip()

    if normalized_source_type == "chunk":
        for chunk in chunks:
            if chunk.chunk_id == normalized_source_ref:
                return RequirementSource(
                    block_id=None,
                    table_id=None,
                    section_id=chunk.section_id,
                    page_start=chunk.page_start,
                    page_end=chunk.page_end,
                    text=chunk.text,
                )

    if normalized_source_type == "table" and tables:
        for table in tables:
            if table.table_id == normalized_source_ref:
                return RequirementSource(
                    block_id=None,
                    table_id=table.table_id,
                    section_id=table.section_id,
                    page_start=table.page_start,
                    page_end=table.page_end,
                    text=" | ".join(table.headers) if table.headers else None,
                )

    return RequirementSource(
        block_id=None,
        table_id=None,
        section_id=product.source_section_id,
        page_start=product.page_start,
        page_end=product.page_end,
        text=None,
    )


def _build_requirement_from_payload(
    item: dict[str, Any],
    product: ExtractedProduct,
    chunks: list[ContextChunk],
    tables: list[ExtractedTable] | None = None,
) -> ExtractedRequirement:
    """
    Convert one LLM requirement item into ExtractedRequirement.
    """
    source = _resolve_requirement_source(
        source_type=str(item.get("source_type", "")),
        source_ref=str(item.get("source_ref", "")),
        product=product,
        chunks=chunks,
        tables=tables,
    )

    return ExtractedRequirement(
        name=str(item.get("name", "")).strip(),
        operator=str(item.get("operator", "")).strip(),
        value=str(item.get("value", "")).strip(),
        source=source,
    )


class LLMExtractionService:
    """
    High-level service for LLM-based extraction tasks.
    """

    def __init__(self, client: LLMClient | None = None) -> None:
        self.client = client or LLMClient()

    def extract_tender_metadata_from_text(self, document_excerpt: str) -> TenderMetadata:
        """
        Use the LLM to extract tender metadata from a document excerpt.
        """
        prompt = build_tender_metadata_prompt(document_excerpt)
        raw_response = self.client.generate(prompt)

        payload = parse_llm_json_response(raw_response)
        validated_payload = validate_tender_metadata_payload(payload)

        return TenderMetadata(
            code=validated_payload["code"].strip() or None,
            designation=validated_payload["designation"].strip() or None,
        )

    def extract_product_requirements(
        self,
        product: ExtractedProduct,
        chunks: list[ContextChunk],
        tables: list[ExtractedTable] | None = None,
    ) -> list[ExtractedRequirement]:
        """
        Use the LLM to extract requirements for a specific product.
        """
        prompt = build_product_requirements_prompt(
            product=product,
            chunks=chunks,
            tables=tables,
        )
        raw_response = self.client.generate(prompt)

        payload = parse_llm_json_response(raw_response)
        validated_payload = validate_requirements_payload(payload)

        requirements: list[ExtractedRequirement] = []

        for item in validated_payload["requirements"]:
            requirements.append(
                _build_requirement_from_payload(
                    item=item,
                    product=product,
                    chunks=chunks,
                    tables=tables,
                )
            )

        return requirements

    def extract_product_requirements_from_single_table(
        self,
        product: ExtractedProduct,
        table: ExtractedTable,
    ) -> list[ExtractedRequirement]:
        """
        Use the LLM to extract requirements from a single table for a given product.
        """
        prompt = build_table_requirements_prompt(
            product_name=product.name,
            table=table,
        )
        raw_response = self.client.generate(prompt)

        payload = parse_llm_json_response(raw_response)
        validated_payload = validate_requirements_payload(payload)

        requirements: list[ExtractedRequirement] = []

        for item in validated_payload["requirements"]:
            source = RequirementSource(
                block_id=None,
                table_id=table.table_id,
                section_id=table.section_id,
                page_start=table.page_start,
                page_end=table.page_end,
                text=" | ".join(table.headers) if table.headers else None,
            )

            requirements.append(
                ExtractedRequirement(
                    name=str(item.get("name", "")).strip(),
                    operator=str(item.get("operator", "")).strip(),
                    value=str(item.get("value", "")).strip(),
                    source=source,
                )
            )

        return requirements