"""Statement parsing entry point: bytes in, clean transactions out."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .normalize import RawTransaction, StatementParseError, detect_currency
from .pdf import parse_pdf
from .tabular import parse_csv, parse_xlsx

__all__ = ["ParsedStatement", "StatementParseError", "RawTransaction", "parse_statement", "detect_file_type"]

SUPPORTED_EXTENSIONS = (".csv", ".pdf", ".xlsx", ".txt")


@dataclass
class ParsedStatement:
    transactions: list[RawTransaction]
    file_type: str
    parser: str
    currency: str
    warnings: list[str] = field(default_factory=list)


def detect_file_type(filename: str, data: bytes) -> str:
    """Trust the file's magic bytes over its extension."""
    head = data[:8]
    if head.startswith(b"%PDF"):
        return "pdf"
    if head.startswith(b"PK\x03\x04"):
        return "xlsx"
    if head.startswith(b"\xd0\xcf\x11\xe0"):
        raise StatementParseError("Old .xls files aren't supported. Please re-save as .xlsx or export as CSV.")
    name = filename.lower()
    if name.endswith(".pdf") or name.endswith(".xlsx"):
        raise StatementParseError("The file's contents don't match its extension. Is the file corrupted?")
    if name.endswith((".csv", ".txt")) or b"\x00" not in data[:1024]:
        return "csv"
    raise StatementParseError("Unsupported file type. Upload a CSV, Excel (.xlsx) or PDF statement.")


def parse_statement(
    filename: str,
    data: bytes,
    *,
    password: Optional[str] = None,
    default_currency: str = "INR",
    max_transactions: int = 5000,
) -> ParsedStatement:
    if not data:
        raise StatementParseError("The uploaded file is empty.")

    file_type = detect_file_type(filename, data)
    if file_type == "pdf":
        txns, warnings, text, parser = parse_pdf(data, password)
    elif file_type == "xlsx":
        txns, warnings, text = parse_xlsx(data)
        parser = "xlsx"
    else:
        txns, warnings, text = parse_csv(data)
        parser = "csv"

    if len(txns) > max_transactions:
        warnings.append(f"Only the most recent {max_transactions} of {len(txns)} transactions were analyzed.")
        txns = txns[-max_transactions:]

    return ParsedStatement(
        transactions=txns,
        file_type=file_type,
        parser=parser,
        currency=detect_currency(text, default_currency),
        warnings=warnings,
    )
