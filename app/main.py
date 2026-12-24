"""The FastAPI app: API routes, error format of BRD 11.3, and the background worker."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy.engine import Engine

from fastapi.staticfiles import StaticFiles

from app import api, api_misc, pages
from app.deps import AppContext
from app.worker import NO_ANSWER, PATRAM_DOWN, Worker
from core import config
from core.intake import FileNotAllowed
from core.readers import make_reader
from core.readers.base import ReaderBackend, ReaderError, ReaderUnavailable
from core.schema import APP_VERSION, ErrorCode
from store.db import make_engine
from store.errors import ActionError

log = logging.getLogger("billbharosa")
DB_NAME = "billbharosa.db"


def _error(status: int, code: ErrorCode, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code.value, "message": message}}, status_code=status)


def _add_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ActionError)
    async def _action(_: Request, exc: ActionError) -> JSONResponse:
        return JSONResponse(exc.body(), status_code=exc.http)

    @app.exception_handler(FileNotAllowed)
    async def _file(_: Request, exc: FileNotAllowed) -> JSONResponse:
        return _error(400, ErrorCode.FILE_NOT_ALLOWED, str(exc))

    @app.exception_handler(ReaderUnavailable)
    async def _down(_: Request, exc: ReaderUnavailable) -> JSONResponse:
        return _error(502, ErrorCode.PATRAM_NOT_REACHABLE, PATRAM_DOWN)

    @app.exception_handler(ReaderError)
    async def _reader(_: Request, exc: ReaderError) -> JSONResponse:
        log.warning("Patram did not answer: %s", exc)  # details stay in the log
        return _error(502, ErrorCode.PATRAM_NOT_REACHABLE, NO_ANSWER)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = ErrorCode.NOT_FOUND if exc.status_code in (404, 405) else \
            ErrorCode.VALUE_NOT_VALID
        return _error(exc.status_code, code, str(exc.detail)[:200])

    @app.exception_handler(Exception)
    async def _any(_: Request, exc: Exception) -> JSONResponse:
        log.exception("request failed", exc_info=exc)
        return _error(500, ErrorCode.INTERNAL, "Something went wrong. Please try again.")

    @app.exception_handler(RequestValidationError)
    async def _invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        where = ".".join(str(p) for p in first.get("loc", ()) if p != "body")
        return _error(422, ErrorCode.VALUE_NOT_VALID,
                      f"{where or 'request'}: {first.get('msg', 'not valid')}"[:300])


UPLOAD_PATHS = ("/api/bills", "/api/extract")


def _limit_body(app: FastAPI, settings: config.Settings) -> None:
    """Refuse an upload by its Content-Length before the body is read (20 files max)."""
    most = (settings.limits.files * settings.limits.file_mb + 1) * 1024 * 1024

    @app.middleware("http")
    async def _size(request: Request, call_next):  # noqa: ANN001, ANN202
        if request.method == "POST" and request.url.path.startswith(UPLOAD_PATHS):
            length = request.headers.get("content-length", "0")
            if not length.isascii() or not length.isdigit() or int(length) > most:
                return _error(400, ErrorCode.FILE_NOT_ALLOWED, "The upload is too large")
        return await call_next(request)


def create_app(*, engine: Engine | None = None, reader: ReaderBackend | None = None,
               backend: str | None = None, data_dir: Path | None = None,
               results_dir: Path | None = None, settings: config.Settings | None = None,
               today: date | None = None, manual_worker: bool = False) -> FastAPI:
    env = config.load_env()
    settings = settings or config.load_settings()
    data_dir = Path(data_dir or env.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    engine = engine or make_engine(data_dir / DB_NAME)
    backend = backend or env.reader_backend
    reader = reader or make_reader(backend)
    pass_mark = config.load_pass_mark()
    worker = Worker(engine, reader, settings=settings, pass_mark=pass_mark, today=today,
                    manual=manual_worker)
    context = AppContext(engine=engine, reader=reader, backend=backend, worker=worker,
                         settings=settings, pass_mark=pass_mark, data_dir=data_dir,
                         results_dir=Path(results_dir or config.ROOT / "results"),
                         exports_dir=config.ROOT / "exports", today=today)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        worker.recover()  # bills left in READING go back to UPLOADED (BRD 10.5)
        yield
        worker.shutdown()

    app = FastAPI(title="BillBharosa", version=APP_VERSION, lifespan=lifespan)
    app.state.ctx = context
    _add_error_handlers(app)
    _limit_body(app, settings)
    app.include_router(api.router)
    app.include_router(api_misc.router)
    app.include_router(pages.router)
    app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")),
              name="static")
    return app
