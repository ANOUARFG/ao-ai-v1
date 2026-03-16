from __future__ import annotations

from fastapi import FastAPI

from api.routes import router
from core.config import load_config


OPENAPI_TAGS = [
    {
        "name": "System",
        "description": "System and health endpoints.",
    },
    {
        "name": "Documents",
        "description": "Document ingestion and structure analysis endpoints.",
    },
]


def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application.
    """
    config = load_config()

    app = FastAPI(
        title=config["app_name"],
        version=config["version"],
        description=(
            "Tender AI Service provides document ingestion, structure detection, "
            "logical block reconstruction, table extraction, and contextual chunking."
        ),
        debug=config["debug"],
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        openapi_tags=OPENAPI_TAGS,
    )

    app.include_router(router)

    return app


app = create_app()