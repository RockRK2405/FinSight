"""FastAPI application.

Stateless by design: uploads are parsed in memory and never written to disk;
the browser keeps the analysis and sends transactions back with each chat or
re-analysis request. This is what makes it safe and cheap to run as a Vercel
serverless function, where memory and disk don't survive between requests.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

from fastapi import APIRouter, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse

from . import __version__
from .analytics import analyze, build_transactions, transactions_from_inputs
from .assistant import answer
from .assistant.providers import get_provider
from .categorizer import EXPENSE_CATEGORIES, INCOME_CATEGORIES
from .config import get_settings
from .models import Analysis, ChatRequest, ChatResponse, HealthResponse, ReanalyzeRequest, SourceInfo
from .parsers import StatementParseError, parse_statement
from .sample import sample_csv, sample_transactions

log = logging.getLogger("finsight")
PREFIX = "/api/py"
_CURRENCY = re.compile(r"^[A-Z]{3}$")

app = FastAPI(
    title="FinSight API",
    description="Analyze bank statements (CSV, Excel, PDF) and chat with an AI assistant about your money.",
    version=__version__,
    docs_url=f"{PREFIX}/docs",
    redoc_url=None,
    openapi_url=f"{PREFIX}/openapi.json",
)

_settings = get_settings()
if _settings.allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_settings.allowed_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )


@app.exception_handler(StatementParseError)
async def _parse_error(_: Request, exc: StatementParseError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
    log.exception("Unhandled error: %s", type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on our side. Please try again."})


router = APIRouter(prefix=PREFIX)


def _currency(value: Optional[str], fallback: str) -> str:
    value = (value or "").strip().upper()
    return value if _CURRENCY.match(value) else fallback


@router.get("/health", response_model=HealthResponse, tags=["System"])
def health() -> HealthResponse:
    settings = get_settings()
    provider = get_provider(settings)
    return HealthResponse(
        status="ok",
        version=__version__,
        llm_enabled=provider is not None,
        llm_provider=provider.name if provider else "rules",
        llm_model=provider.model if provider else None,
    )


@router.get("/categories", tags=["System"])
def categories() -> dict[str, list[str]]:
    return {"expense": EXPENSE_CATEGORIES, "income": INCOME_CATEGORIES}


@router.post("/analyze", response_model=Analysis, tags=["Statements"])
async def analyze_statement(
    file: UploadFile = File(..., description="CSV, Excel (.xlsx) or text-based PDF statement"),
    password: Optional[str] = Form(None, description="Password for protected PDFs"),
    currency: Optional[str] = Form(None, description="Override detected currency (ISO code, e.g. INR)"),
) -> Analysis:
    settings = get_settings()
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File is too large. The limit is "
                                                    f"{settings.max_upload_bytes // (1024 * 1024)} MB.")
    filename = (file.filename or "statement").rsplit("/", 1)[-1].rsplit("\\", 1)[-1][:200]
    parsed = parse_statement(
        filename, data, password=password, default_currency=settings.default_currency,
        max_transactions=settings.max_transactions,
    )
    txns = build_transactions(parsed.transactions)
    return analyze(
        txns,
        _currency(currency, parsed.currency),
        SourceInfo(filename=filename, file_type=parsed.file_type, parser=parsed.parser),
        parsed.warnings,
    )


@router.post("/reanalyze", response_model=Analysis, tags=["Statements"])
def reanalyze(body: ReanalyzeRequest) -> Analysis:
    """Recompute the dashboard from edited transactions (e.g. after re-categorizing)."""
    txns = transactions_from_inputs(body.transactions)
    if not txns:
        raise HTTPException(status_code=422, detail="No non-zero transactions to analyze.")
    return analyze(txns, _currency(body.currency, "INR"),
                   SourceInfo(filename=body.filename, file_type="json", parser="client"))


@router.get("/sample", response_model=Analysis, tags=["Statements"])
def sample(currency: Optional[str] = None) -> Analysis:
    return analyze(build_transactions(sample_transactions()), _currency(currency, "INR"),
                   SourceInfo(filename="demo-statement.csv", file_type="sample", parser="sample"))


@router.get("/sample.csv", response_class=PlainTextResponse, tags=["Statements"])
def sample_file() -> PlainTextResponse:
    return PlainTextResponse(sample_csv(), media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="finsight-demo-statement.csv"'})


@router.post("/chat", response_model=ChatResponse, tags=["Assistant"])
def chat(body: ChatRequest) -> ChatResponse:
    txns = transactions_from_inputs(body.transactions)
    if not txns:
        raise HTTPException(status_code=422, detail="No transactions were provided.")
    analysis = analyze(txns, _currency(body.currency, "INR"),
                       SourceInfo(filename="chat", file_type="json", parser="client"))
    return answer(body.question.strip(), analysis, body.history, get_settings())


app.include_router(router)
