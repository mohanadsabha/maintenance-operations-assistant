import logging

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.api import system, tickets
from app.core.config import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Maintenance Operations Assistant API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(OperationalError)
    async def database_unavailable(request: Request, exc: OperationalError) -> JSONResponse:
        # A handled error keeps the CORS headers, so the UI can show the message.
        logging.getLogger(__name__).error("Database unavailable: %s", exc.orig)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Database unavailable. Is Postgres running?"},
        )

    app.include_router(tickets.router)
    app.include_router(system.router)
    if settings.openrouter_api_key is None:
        logging.getLogger(__name__).warning(
            "OPENROUTER_API_KEY is not set: tickets will get fallback category and summary"
        )
    return app


app = create_app()
