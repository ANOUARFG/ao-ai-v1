from __future__ import annotations

import re
from typing import Any

from core.constants import DEFAULT_CHUNK_OVERLAP, MAX_CHUNK_SIZE
from lib.id_generator import next_id
from models.schemas import ContextChunk, DocumentSection, LogicalBlock


def _resolve_section_title(
    section_id: str | None,
    sections: list[DocumentSection],
) -> str | None:
    """
    Resolve the title associated with a section identifier.
    """
    if section_id is None:
        return None

    for section in sections:
        if section.section_id == section_id:
            return section.title

    return None


def _build_chunk_context(
    section_id: str | None,
    sections: list[DocumentSection],
    block_types: list[str],
    source_pages: list[int],
) -> dict[str, Any]:
    """
    Build the metadata context associated with a chunk.
    """
    return {
        "section_title": _resolve_section_title(section_id, sections),
        "block_types": sorted(set(block_types)),
        "source_pages": sorted(set(source_pages)),
    }


def _create_chunk(
    section_id: str | None,
    page_start: int,
    page_end: int,
    text: str,
    sections: list[DocumentSection],
    block_types: list[str],
    source_pages: list[int],
) -> ContextChunk:
    """
    Create a contextual chunk instance.
    """
    return ContextChunk(
        chunk_id=next_id("chk"),
        section_id=section_id,
        page_start=page_start,
        page_end=page_end,
        context=_build_chunk_context(
            section_id=section_id,
            sections=sections,
            block_types=block_types,
            source_pages=source_pages,
        ),
        text=text.strip(),
    )


def _estimate_joined_length(parts: list[str]) -> int:
    """
    Estimate the character length of joined text parts.
    """
    if not parts:
        return 0

    return len("\n".join(part.strip() for part in parts if part.strip()).strip())


def _extract_overlap_text(text: str, overlap_size: int) -> str:
    """
    Extract a tail overlap from a text.

    Preference order:
    - sentence-aware cut when possible
    - fallback to raw character cut
    """
    normalized_text = text.strip()

    if not normalized_text or overlap_size <= 0:
        return ""

    if len(normalized_text) <= overlap_size:
        return normalized_text

    tail = normalized_text[-overlap_size:].strip()

    sentence_boundary_match = re.search(r"([.!?]\s+)([^.!?]+)$", tail)
    if sentence_boundary_match:
        candidate = sentence_boundary_match.group(2).strip()
        if candidate:
            return candidate

    return tail


def _split_text_by_sentences(text: str) -> list[str]:
    """
    Split text into sentence-like units.

    This is heuristic-based and intentionally lightweight.
    """
    normalized_text = text.strip()
    if not normalized_text:
        return []

    parts = re.split(r"(?<=[.!?;:])\s+", normalized_text)
    return [part.strip() for part in parts if part.strip()]


def _split_long_text(
    text: str,
    max_chunk_size: int,
) -> list[str]:
    """
    Split a long text into smaller parts that fit within max_chunk_size.

    Strategy:
    1. split by sentences
    2. accumulate sentences until the size limit is reached
    3. if a single sentence is still too long, split it by hard character limit
    """
    normalized_text = text.strip()
    if not normalized_text:
        return []

    if len(normalized_text) <= max_chunk_size:
        return [normalized_text]

    sentences = _split_text_by_sentences(normalized_text)
    if not sentences:
        return [
            normalized_text[i:i + max_chunk_size].strip()
            for i in range(0, len(normalized_text), max_chunk_size)
            if normalized_text[i:i + max_chunk_size].strip()
        ]

    chunks: list[str] = []
    current_parts: list[str] = []

    for sentence in sentences:
        if len(sentence) > max_chunk_size:
            if current_parts:
                chunks.append(" ".join(current_parts).strip())
                current_parts = []

            hard_splits = [
                sentence[i:i + max_chunk_size].strip()
                for i in range(0, len(sentence), max_chunk_size)
                if sentence[i:i + max_chunk_size].strip()
            ]
            chunks.extend(hard_splits)
            continue

        candidate_parts = current_parts + [sentence]
        candidate_text = " ".join(candidate_parts).strip()

        if len(candidate_text) <= max_chunk_size:
            current_parts.append(sentence)
        else:
            if current_parts:
                chunks.append(" ".join(current_parts).strip())
            current_parts = [sentence]

    if current_parts:
        chunks.append(" ".join(current_parts).strip())

    return chunks


def _expand_block_to_sub_blocks(
    block: LogicalBlock,
    max_chunk_size: int,
) -> list[LogicalBlock]:
    """
    Expand a logical block into sub-blocks if its text exceeds max_chunk_size.
    """
    block_text = block.text.strip()

    if not block_text:
        return []

    if len(block_text) <= max_chunk_size:
        return [block]

    split_parts = _split_long_text(block_text, max_chunk_size)
    sub_blocks: list[LogicalBlock] = []

    for part in split_parts:
        sub_blocks.append(
            LogicalBlock(
                block_id=next_id("blkpart"),
                section_id=block.section_id,
                page_start=block.page_start,
                page_end=block.page_end,
                block_type=block.block_type,
                text=part,
            )
        )

    return sub_blocks


def _normalize_blocks_for_chunking(
    logical_blocks: list[LogicalBlock],
    max_chunk_size: int,
) -> list[LogicalBlock]:
    """
    Normalize logical blocks so that no individual block exceeds max_chunk_size.
    """
    normalized_blocks: list[LogicalBlock] = []

    for block in logical_blocks:
        normalized_blocks.extend(_expand_block_to_sub_blocks(block, max_chunk_size))

    return normalized_blocks


def build_contextual_chunks(
    logical_blocks: list[LogicalBlock],
    sections: list[DocumentSection],
    max_chunk_size: int = MAX_CHUNK_SIZE,
    overlap_size: int = DEFAULT_CHUNK_OVERLAP,
) -> list[ContextChunk]:
    """
    Build contextual chunks from logical blocks.

    Production strategy:
    - normalize large blocks first
    - group blocks by section while preserving coherence
    - enforce max chunk size
    - preserve overlap when staying inside the same section
    - attach metadata for traceability
    """
    if max_chunk_size <= 0:
        raise ValueError("max_chunk_size must be greater than 0")

    if overlap_size < 0:
        raise ValueError("overlap_size must be greater than or equal to 0")

    if overlap_size >= max_chunk_size:
        raise ValueError("overlap_size must be smaller than max_chunk_size")

    if not logical_blocks:
        return []

    normalized_blocks = _normalize_blocks_for_chunking(logical_blocks, max_chunk_size)
    chunks: list[ContextChunk] = []

    current_section_id: str | None = None
    current_parts: list[str] = []
    current_block_types: list[str] = []
    current_source_pages: list[int] = []
    current_page_start = 0
    current_page_end = 0

    for block in normalized_blocks:
        block_text = block.text.strip()

        if not block_text:
            continue

        if not current_parts:
            current_section_id = block.section_id
            current_parts = [block_text]
            current_block_types = [block.block_type]
            current_source_pages = list(range(block.page_start, block.page_end + 1))
            current_page_start = block.page_start
            current_page_end = block.page_end
            continue

        same_section = block.section_id == current_section_id
        candidate_parts = current_parts + [block_text]
        candidate_length = _estimate_joined_length(candidate_parts)

        if same_section and candidate_length <= max_chunk_size:
            current_parts.append(block_text)
            current_block_types.append(block.block_type)
            current_source_pages.extend(range(block.page_start, block.page_end + 1))
            current_page_end = block.page_end
            continue

        current_text = "\n".join(current_parts).strip()

        chunks.append(
            _create_chunk(
                section_id=current_section_id,
                page_start=current_page_start,
                page_end=current_page_end,
                text=current_text,
                sections=sections,
                block_types=current_block_types,
                source_pages=current_source_pages,
            )
        )

        overlap_text = _extract_overlap_text(current_text, overlap_size)

        if same_section and overlap_text:
            current_section_id = block.section_id
            current_parts = [overlap_text, block_text]
            current_block_types = ["overlap", block.block_type]
            current_source_pages = [current_page_end] + list(range(block.page_start, block.page_end + 1))
            current_page_start = current_page_end
            current_page_end = block.page_end

            while _estimate_joined_length(current_parts) > max_chunk_size and len(current_parts) > 1:
                current_parts.pop(0)
                if current_block_types:
                    current_block_types.pop(0)

            if _estimate_joined_length(current_parts) > max_chunk_size:
                current_parts = [block_text]
                current_block_types = [block.block_type]
                current_source_pages = list(range(block.page_start, block.page_end + 1))
                current_page_start = block.page_start
                current_page_end = block.page_end
        else:
            current_section_id = block.section_id
            current_parts = [block_text]
            current_block_types = [block.block_type]
            current_source_pages = list(range(block.page_start, block.page_end + 1))
            current_page_start = block.page_start
            current_page_end = block.page_end

    if current_parts:
        chunks.append(
            _create_chunk(
                section_id=current_section_id,
                page_start=current_page_start,
                page_end=current_page_end,
                text="\n".join(current_parts),
                sections=sections,
                block_types=current_block_types,
                source_pages=current_source_pages,
            )
        )

    return chunks