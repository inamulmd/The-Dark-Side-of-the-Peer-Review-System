import json
import logging
import time
from collections.abc import Awaitable, Callable
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import (
    analysis,
    analytics,
    auth,
    blind,
    editorial,
    manuscripts,
    matching,
    reviews,
    screening,
    semantic,
    similarity,
    workspace,
)
from app.config import settings
from app.security import DB
from app.workers.pdf import lifespan

app = FastAPI(title="PeerLens", version="0.3.0", lifespan=lifespan)
log = logging.getLogger("uvicorn.error")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(blind.router, prefix="/api/v1")
app.include_router(editorial.router, prefix="/api/v1")
app.include_router(analytics.router, prefix="/api/v1")
app.include_router(workspace.router, prefix="/api/v1")
app.include_router(manuscripts.router, prefix="/api/v1")
app.include_router(semantic.router, prefix="/api/v1")
app.include_router(matching.router, prefix="/api/v1")
app.include_router(screening.router, prefix="/api/v1")
app.include_router(similarity.router, prefix="/api/v1")
app.include_router(reviews.router, prefix="/api/v1")
app.include_router(analysis.router, prefix="/api/v1")


def error(
    request: Request, status: int, message: str, headers: dict[str, str] | None = None
) -> JSONResponse:
    return JSONResponse(
        {"code": status, "message": message, "request_id": request.state.trace},
        status_code=status,
        headers=headers,
    )


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    return error(request, exc.status_code, exc.detail, dict(exc.headers or {}))


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
    return error(request, 422, "Check the required fields and their format.")


@app.middleware("http")
async def boundary(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    request.state.trace = uuid4().hex
    start = time.perf_counter()
    try:
        if (
            request.method not in ("GET", "HEAD")
            and request.headers.get("origin") != settings().origin
        ):
            response: Response = error(request, 403, "Open PeerLens at its configured address.")
        elif (
            request.url.path.rstrip("/").endswith("/upload")
            and request.method == "POST"
            and not request.headers.get("content-length", "").isdigit()
        ):
            response = error(request, 411, "Include the upload length.")
        elif (
            request.url.path.rstrip("/").endswith("/upload")
            and request.method == "POST"
            and int(request.headers["content-length"]) > 21 * 1024 * 1024
        ):
            response = error(request, 413, "PDFs must be at most 20 MiB.")
        else:
            response = await call_next(request)
    except SQLAlchemyError as exc:
        log.error("database_failure %s %s", request.state.trace, type(exc).__name__)
        response = error(request, 503, "Database unavailable. Please retry.")
    except Exception as exc:
        log.error("request_failure %s %s", request.state.trace, type(exc).__name__)
        response = error(request, 500, "Request failed. Please retry.")
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Request-Id"] = request.state.trace
    response.headers["X-Content-Type-Options"] = "nosniff"
    log.info(
        json.dumps(
            {
                "request_id": request.state.trace,
                "method": request.method,
                "route": getattr(request.scope.get("route"), "path", None),
                "status": response.status_code,
                "ms": round((time.perf_counter() - start) * 1000, 1),
            }
        )
    )
    return response


@app.get("/api/v1/health")
def health(conn: DB) -> dict[str, str]:
    ready = conn.scalar(
        text("""
        SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname='vector')
        AND (SELECT count(*) FROM roles)=4 AND to_regclass('public.pdf_jobs') IS NOT NULL
        AND to_regclass('public.representations') IS NOT NULL
        AND to_regclass('public.ranking_runs') IS NOT NULL
        AND to_regclass('public.review_offers') IS NOT NULL
        AND to_regclass('public.reviews') IS NOT NULL
    """)
    )
    if not ready:
        raise HTTPException(503, "Database needs migration.")
    return {"status": "ready"}
