SUPPORTED_EXTENSIONS = {"pdf", "docx", "txt"}

SECTION_PATTERNS = [
    r"^\d+(?:\.\d+)*\s+.+$",
    r"^(CHAPITRE|SECTION|ARTICLE)\s+.+$",
    r"^[A-Z][A-Z\s\-\:]{4,}$",
]

BULLET_PREFIXES = ("-", "*", "•")

DEFAULT_SECTION_TITLE = "Document"

MAX_CHUNK_SIZE = 1800
DEFAULT_CHUNK_OVERLAP = 200