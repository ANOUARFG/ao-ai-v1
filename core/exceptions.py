class DocumentProcessingError(Exception):
    """Base exception for all document processing errors."""


class UnsupportedFileTypeError(DocumentProcessingError):
    """Raised when the uploaded file type is not supported."""


class DocumentReadError(DocumentProcessingError):
    """Raised when a document cannot be read properly."""


class DocumentStructureError(DocumentProcessingError):
    """Raised when the document structure cannot be built correctly."""