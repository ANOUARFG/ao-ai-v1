from __future__ import annotations

from pathlib import Path
import tempfile

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from core.exceptions import DocumentProcessingError
from models.schemas import StructuredDocumentResponse, TenderExtractionResponse
from services.chunk_builder import build_contextual_chunks
from services.document_ingestion import ingest_document
from services.document_structure_builder import build_document_sections
from services.extraction_pipeline import run_extraction_pipeline
from services.logical_block_builder import build_logical_blocks
from services.table_extractor import extract_tables

router = APIRouter()

ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".docx", ".txt"}


@router.get("/", tags=["System"])
def root() -> dict[str, str]:
    return {"message": "Welcome to Tender AI Service"}


@router.get("/health", tags=["System"])
def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "message": "Tender AI Service is running",
    }


async def _save_upload_to_temp_file(file: UploadFile) -> str:
    suffix = Path(file.filename or "document.bin").suffix

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        content = await file.read()
        temp_file.write(content)
        return temp_file.name


def _cleanup_temp_file(temp_path: str | None) -> None:
    if not temp_path:
        return

    try:
        Path(temp_path).unlink(missing_ok=True)
    except Exception:
        pass


def _validate_uploaded_file(file: UploadFile) -> None:
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must have a filename",
        )

    extension = Path(file.filename).suffix.lower()
    if extension not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported uploaded file extension: {extension}",
        )


def _build_structured_document_from_path(
    temp_path: str,
    document_name: str,
) -> StructuredDocumentResponse:
    pages, file_type = ingest_document(temp_path)
    sections = build_document_sections(pages)
    logical_blocks = build_logical_blocks(pages, sections)
    tables = extract_tables(pages, sections)
    chunks = build_contextual_chunks(logical_blocks, sections)

    return StructuredDocumentResponse(
        document_name=document_name,
        file_type=file_type,
        pages=pages,
        sections=sections,
        logical_blocks=logical_blocks,
        tables=tables,
        chunks=chunks,
        status="success",
        message=None,
    )


@router.post(
    "/documents/structure",
    response_model=StructuredDocumentResponse,
    status_code=status.HTTP_200_OK,
    tags=["Documents"],
)
async def structure_document(
    file: UploadFile = File(...),
) -> StructuredDocumentResponse:
    temp_path: str | None = None

    try:
        _validate_uploaded_file(file)
        temp_path = await _save_upload_to_temp_file(file)

        return _build_structured_document_from_path(
            temp_path=temp_path,
            document_name=file.filename or "unknown",
        )

    except DocumentProcessingError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected internal error while structuring document",
        ) from exc

    finally:
        _cleanup_temp_file(temp_path)


@router.post(
    "/documents/extract",
    response_model=TenderExtractionResponse,
    status_code=status.HTTP_200_OK,
    tags=["Documents"],
)
async def extract_document(
    file: UploadFile = File(...),
) -> TenderExtractionResponse:
    temp_path: str | None = None

    try:
        _validate_uploaded_file(file)
        temp_path = await _save_upload_to_temp_file(file)

        structured_document = _build_structured_document_from_path(
            temp_path=temp_path,
            document_name=file.filename or "unknown",
        )

        return run_extraction_pipeline(
            pages=structured_document.pages,
            sections=structured_document.sections,
            logical_blocks=structured_document.logical_blocks,
            chunks=structured_document.chunks,
            tables=structured_document.tables,
        )

    except DocumentProcessingError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected internal error while extracting document data",
        ) from exc

    finally:
        _cleanup_temp_file(temp_path)