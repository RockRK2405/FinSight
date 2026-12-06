"""CSV and Excel (.xlsx) statement parsing."""

from __future__ import annotations

import csv
import io
from typing import Any

from .normalize import RawTransaction, StatementParseError, rows_to_transactions


def decode_text(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def _sniff_delimiter(sample: str) -> str:
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        counts = {d: sample.count(d) for d in (",", ";", "\t", "|")}
        return max(counts, key=counts.get) if any(counts.values()) else ","


def parse_csv(data: bytes) -> tuple[list[RawTransaction], list[str], str]:
    text = decode_text(data)
    if not text.strip():
        raise StatementParseError("The CSV file is empty.")
    delimiter = _sniff_delimiter("\n".join(text.splitlines()[:50]))
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    txns, warnings = rows_to_transactions(rows)
    return txns, warnings, text


def parse_xlsx(data: bytes) -> tuple[list[RawTransaction], list[str], str]:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:  # pragma: no cover - dependency is in requirements
        raise StatementParseError("Excel support is not installed on the server.") from exc

    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:
        raise StatementParseError("Couldn't open the Excel file. Is it a valid .xlsx workbook?") from exc

    last_error: StatementParseError | None = None
    try:
        for sheet in workbook.worksheets:
            rows: list[list[Any]] = [list(r) for r in sheet.iter_rows(values_only=True)]
            if not rows:
                continue
            try:
                txns, warnings = rows_to_transactions(rows)
            except StatementParseError as err:
                last_error = err
                continue
            flat_text = " ".join(str(c) for r in rows[:60] for c in r if c is not None)
            return txns, warnings, flat_text
    finally:
        workbook.close()
    raise last_error or StatementParseError("The Excel workbook has no data.")
