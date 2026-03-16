from __future__ import annotations

from pathlib import Path

import fitz
from docx import Document

from core.exceptions import DocumentReadError
from lib.file_detector import detect_file_type, validate_file_type
from lib.text_cleaner import clean_text
from models.schemas import PageContent


def _read_pdf(file_path: str) -> list[PageContent]:
    pages: list[PageContent] = []

    try:
        with fitz.open(file_path) as pdf:
            for page_index, page in enumerate(pdf, start=1):
                text = clean_text(page.get_text("text"))
                pages.append(PageContent(page_number=page_index, text=text))
    except Exception as exc:
        raise DocumentReadError(f"Unable to read PDF file: {file_path}") from exc

    return pages


def _read_docx(file_path: str) -> list[PageContent]:
    try:
        document = Document(file_path)
        content = "\n".join(
            paragraph.text.strip()
            for paragraph in document.paragraphs
            if paragraph.text and paragraph.text.strip()
        )
        return [PageContent(page_number=1, text=clean_text(content))]
    except Exception as exc:
        raise DocumentReadError(f"Unable to read DOCX file: {file_path}") from exc


def _read_txt(file_path: str) -> list[PageContent]:
    try:
        content = Path(file_path).read_text(encoding="utf-8")
        return [PageContent(page_number=1, text=clean_text(content))]
    except Exception as exc:
        raise DocumentReadError(f"Unable to read TXT file: {file_path}") from exc


def ingest_document(file_path: str) -> tuple[list[PageContent], str]:
    path = Path(file_path)

    if not path.exists():
        raise DocumentReadError(f"File does not exist: {file_path}")

    if not path.is_file():
        raise DocumentReadError(f"Path is not a file: {file_path}")

    file_type = detect_file_type(file_path)
    validate_file_type(file_type)

    if file_type == "pdf":
        pages = _read_pdf(file_path)
    elif file_type == "docx":
        pages = _read_docx(file_path)
    elif file_type == "txt":
        pages = _read_txt(file_path)
    else:
        raise DocumentReadError(f"No reader implemented for file type: {file_type}")

    return pages, file_type