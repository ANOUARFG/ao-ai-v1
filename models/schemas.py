from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field



class PageContent(BaseModel):
    page_number: int = Field(..., ge=1)
    text: str


class DocumentSection(BaseModel):
    section_id: str
    title: str
    page_start: int = Field(..., ge=1)
    page_end: int = Field(..., ge=1)
    parent_section_id: str | None = None


class LogicalBlock(BaseModel):
    block_id: str
    section_id: str | None = None
    page_start: int = Field(..., ge=1)
    page_end: int = Field(..., ge=1)
    block_type: str
    text: str


class ExtractedTable(BaseModel):
    table_id: str
    section_id: str | None = None
    page_start: int = Field(..., ge=1)
    page_end: int = Field(..., ge=1)
    headers: list[str]
    rows: list[list[str]]


class ContextChunk(BaseModel):
    chunk_id: str
    section_id: str | None = None
    page_start: int = Field(..., ge=1)
    page_end: int = Field(..., ge=1)
    context: dict[str, Any]
    text: str


class StructuredDocumentResponse(BaseModel):
    document_name: str
    file_type: str
    pages: list[PageContent]
    sections: list[DocumentSection]
    logical_blocks: list[LogicalBlock]
    tables: list[ExtractedTable]
    chunks: list[ContextChunk]
    status: str
    message: str | None = None


class PageContent(BaseModel):
    page_number: int = Field(..., ge=1)
    text: str


class DocumentSection(BaseModel):
    section_id: str
    title: str
    page_start: int = Field(..., ge=1)
    page_end: int = Field(..., ge=1)
    parent_section_id: str | None = None


class LogicalBlock(BaseModel):
    block_id: str
    section_id: str | None = None
    page_start: int = Field(..., ge=1)
    page_end: int = Field(..., ge=1)
    block_type: str
    text: str


class ExtractedTable(BaseModel):
    table_id: str
    section_id: str | None = None
    page_start: int = Field(..., ge=1)
    page_end: int = Field(..., ge=1)
    headers: list[str]
    rows: list[list[str]]


class ContextChunk(BaseModel):
    chunk_id: str
    section_id: str | None = None
    page_start: int = Field(..., ge=1)
    page_end: int = Field(..., ge=1)
    context: dict[str, Any]
    text: str


class StructuredDocumentResponse(BaseModel):
    document_name: str
    file_type: str
    pages: list[PageContent]
    sections: list[DocumentSection]
    logical_blocks: list[LogicalBlock]
    tables: list[ExtractedTable]
    chunks: list[ContextChunk]
    status: str
    message: str | None = None


class TenderMetadata(BaseModel):
    code: str | None = None
    designation: str | None = None


class RequirementSource(BaseModel):
    block_id: str | None = None
    table_id: str | None = None
    section_id: str | None = None
    page_start: int = Field(..., ge=1)
    page_end: int = Field(..., ge=1)
    text: str | None = None


class ExtractedRequirement(BaseModel):
    name: str
    operator: str
    value: str
    source: RequirementSource


class ExtractedProduct(BaseModel):
    name: str
    source_section_id: str | None = None
    page_start: int = Field(..., ge=1)
    page_end: int = Field(..., ge=1)
    requirements: list[ExtractedRequirement] = Field(default_factory=list)


class TenderExtractionResponse(BaseModel):
    tender: TenderMetadata
    products: list[ExtractedProduct] = Field(default_factory=list)
    status: str
    message: str | None = None