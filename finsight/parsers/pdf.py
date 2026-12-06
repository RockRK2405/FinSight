"""PDF statement parsing for text-based (not scanned) PDFs.

It tries three ways to read the statement and keeps the one that finds the most
transactions:

1. Ruled tables, read with pdfplumber's table extractor.
2. Word layout: find the header row, then match each number on a line to the
   nearest column header (Withdrawal / Deposit / Amount / Balance).
3. Plain text lines read with a regex. Whether each amount is money in or out
   comes from the running balance.

The old version ran a deep-learning OCR model on every upload. That needed
PyTorch, took tens of seconds, and could not run on serverless. Almost every
bank PDF has a text layer, so pdfplumber is fast and exact.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from typing import Optional

from .normalize import (
    RawTransaction,
    StatementParseError,
    apply_balance_signs,
    apply_keyword_signs,
    chronological,
    classify_header,
    parse_amount,
    parse_date,
    rows_to_transactions,
)

_AMOUNT_TOKEN = re.compile(r"^[-+(]?(₹|\$|€|£|Rs\.?)?\d{1,3}(,\d{2,3})*(\.\d{1,2})[)\-]?(Cr|Dr|CR|DR)?$|^[-+(]?(₹|\$|€|£|Rs\.?)?\d+\.\d{1,2}[)\-]?(Cr|Dr|CR|DR)?$")
_SIGN_TOKEN = re.compile(r"^(Cr|Dr|CR|DR|cr|dr)\.?$")
_DATE_TEXT = r"(\d{1,2}[-/. ](?:\d{1,2}|[A-Za-z]{3,9})[-/. ,]{1,2}\d{2,4}|\d{4}-\d{2}-\d{2})"
_TEXT_LINE = re.compile(
    rf"^{_DATE_TEXT}\s+(?P<desc>.+?)\s+(?P<a1>[-(]?[\d,]+\.\d{{1,2}}\)?(?:\s?(?:Cr|Dr|CR|DR))?)"
    rf"(?:\s+(?P<a2>[-(]?[\d,]+\.\d{{1,2}}\)?(?:\s?(?:Cr|Dr|CR|DR))?))?"
    rf"(?:\s+(?P<a3>[-(]?[\d,]+\.\d{{1,2}}\)?(?:\s?(?:Cr|Dr|CR|DR))?))?\s*$"
)
_OPENING_BALANCE = re.compile(
    r"(opening balance|balance brought forward|brought forward|b/f|previous balance)[^\d\-]{0,20}(-?[\d,]+\.\d{2})",
    re.IGNORECASE,
)
_FOOTER_HINT = re.compile(r"\b(page \d+|statement|generated|computer|customer care|total|closing balance)\b", re.I)
_NUMERIC_ROLES = ("debit", "credit", "amount", "balance")


@dataclass
class _Word:
    text: str
    x0: float
    x1: float
    top: float

    @property
    def center(self) -> float:
        return (self.x0 + self.x1) / 2


@dataclass
class _Anchor:
    role: str
    x0: float
    x1: float

    @property
    def center(self) -> float:
        return (self.x0 + self.x1) / 2

    def distance(self, w: _Word) -> float:
        return min(abs(w.x0 - self.x0), abs(w.x1 - self.x1), abs(w.center - self.center))


def parse_pdf(data: bytes, password: Optional[str] = None) -> tuple[list[RawTransaction], list[str], str, str]:
    """Return (transactions, warnings, full_text, strategy_name)."""
    try:
        import pdfplumber
    except ImportError as exc:  # pragma: no cover
        raise StatementParseError("PDF support is not installed on the server.") from exc

    try:
        pdf = pdfplumber.open(io.BytesIO(data), password=password or "")
    except Exception as exc:
        name = type(exc).__name__.lower()
        if "password" in name or "encrypt" in str(exc).lower():
            raise StatementParseError(
                "This PDF is password-protected. Enter the statement password and try again."
                if not password else "That password didn't unlock the PDF. Please check it and try again."
            ) from exc
        raise StatementParseError("Couldn't open the PDF. The file may be damaged.") from exc

    with pdf:
        try:
            pages = list(pdf.pages)
            texts = [page.extract_text() or "" for page in pages]
        except Exception as exc:
            if "password" in type(exc).__name__.lower():
                raise StatementParseError("This PDF is password-protected. Enter the statement password and try again.") from exc
            raise StatementParseError("Couldn't read text from this PDF.") from exc

        full_text = "\n".join(texts)
        if len(full_text.strip()) < 20:
            raise StatementParseError(
                "This PDF has no text layer (it looks like a scanned image). Please download a digital "
                "statement from your bank, or export it as CSV/Excel."
            )

        candidates: list[tuple[str, list[RawTransaction], list[str]]] = []
        for name, strategy in (("pdf-table", _from_tables), ("pdf-layout", _from_layout)):
            try:
                txns, warns = strategy(pages)
                if txns:
                    candidates.append((name, txns, warns))
            except StatementParseError:
                continue

    try:
        txns, warns = _from_text(full_text)
        candidates.append(("pdf-text", txns, warns))
    except StatementParseError:
        pass

    if not candidates:
        raise StatementParseError(
            "Couldn't find any transactions in this PDF. Try exporting the statement as CSV or Excel instead."
        )
    name, txns, warns = max(candidates, key=lambda c: len(c[1]))  # max() keeps the first on ties
    return txns, warns, full_text, name


# --------------------------------------------------------------------------- strategy 1

def _from_tables(pages) -> tuple[list[RawTransaction], list[str]]:
    rows = []
    for page in pages:
        for table in page.extract_tables() or []:
            rows.extend([cell if cell is not None else "" for cell in row] for row in table)
    if not rows:
        raise StatementParseError("no tables")
    return rows_to_transactions(rows)


# --------------------------------------------------------------------------- strategy 2

def _lines(page) -> list[list[_Word]]:
    words = [
        _Word(w["text"], float(w["x0"]), float(w["x1"]), float(w["top"]))
        for w in page.extract_words(x_tolerance=1.5, y_tolerance=3, keep_blank_chars=False)
    ]
    words.sort(key=lambda w: (round(w.top), w.x0))
    lines: list[list[_Word]] = []
    for w in words:
        if lines and abs(lines[-1][0].top - w.top) <= 3:
            lines[-1].append(w)
        else:
            lines.append([w])
    for line in lines:
        line.sort(key=lambda w: w.x0)
    return lines


def _phrases(line: list[_Word], gap: float = 7.0) -> list[_Word]:
    """Merge words that sit close together into header phrases ("Withdrawal Amt.")."""
    merged: list[_Word] = []
    for w in line:
        if merged and w.x0 - merged[-1].x1 <= gap:
            last = merged[-1]
            merged[-1] = _Word(f"{last.text} {w.text}", last.x0, w.x1, last.top)
        else:
            merged.append(_Word(w.text, w.x0, w.x1, w.top))
    return merged


def _header_anchors(line: list[_Word]) -> Optional[dict[str, _Anchor]]:
    anchors: dict[str, _Anchor] = {}
    for phrase in _phrases(line):
        role = classify_header(phrase.text)
        if role and role not in anchors:
            anchors[role] = _Anchor(role, phrase.x0, phrase.x1)
    if "date" not in anchors and "value_date" in anchors:
        anchors["date"] = anchors.pop("value_date")
    if "date" in anchors and any(r in anchors for r in ("debit", "credit", "amount")):
        return anchors
    return None


def _leading_date(line: list[_Word]) -> tuple[Optional[object], int]:
    for n in (3, 2, 1):
        if len(line) >= n:
            d = parse_date(" ".join(w.text for w in line[:n]))
            if d:
                return d, n
    return None, 0


def _from_layout(pages) -> tuple[list[RawTransaction], list[str]]:
    anchors: Optional[dict[str, _Anchor]] = None
    txns: list[RawTransaction] = []
    unsigned = True
    last: Optional[RawTransaction] = None

    for page in pages:
        for line in _lines(page):
            found = _header_anchors(line)
            if found:
                anchors, last = found, None
                continue
            if anchors is None:
                continue

            date, used = _leading_date(line)
            rest = line[used:]
            amounts: list[tuple[_Word, float]] = []
            text_words: list[_Word] = []
            for i, w in enumerate(rest):
                if _AMOUNT_TOKEN.match(w.text):
                    value = parse_amount(w.text)
                    nxt = rest[i + 1].text if i + 1 < len(rest) else ""
                    if value is not None and _SIGN_TOKEN.match(nxt):
                        value = parse_amount(f"{w.text} {nxt}")
                    if value is not None:
                        amounts.append((w, value))
                elif _SIGN_TOKEN.match(w.text) and amounts:
                    continue
                elif not amounts and parse_date(w.text) is None:
                    text_words.append(w)

            if date is None:
                # Wrapped narration lines continue the previous transaction.
                desc_anchor = anchors.get("description")
                if (last and not amounts and line and desc_anchor
                        and line[0].x0 >= desc_anchor.x0 - 8 and not _FOOTER_HINT.search(" ".join(w.text for w in line))):
                    last.description = f"{last.description} {' '.join(w.text for w in line)}"[:300]
                continue
            if not amounts:
                continue

            ref_anchor = anchors.get("ref")
            desc_anchor = anchors.get("description")
            if ref_anchor and desc_anchor:
                text_words = [w for w in text_words if desc_anchor.distance(w) <= ref_anchor.distance(w)]
            description = " ".join(w.text for w in text_words).strip() or "Transaction"

            values: dict[str, float] = {}
            numeric_anchors = [anchors[r] for r in _NUMERIC_ROLES if r in anchors]
            for word, value in amounts:
                role = min(numeric_anchors, key=lambda a: a.distance(word)).role
                values.setdefault(role, value)

            if "debit" in values or "credit" in values:
                amount = abs(values.get("credit", 0.0)) - abs(values.get("debit", 0.0))
                unsigned = False
            elif "amount" in values:
                amount = values["amount"]
                if amount < 0:
                    unsigned = False
            else:
                continue
            if amount == 0:
                continue
            last = RawTransaction(date, description, amount, values.get("balance"))
            txns.append(last)

    if not txns:
        raise StatementParseError("no layout transactions")
    warnings: list[str] = []
    if unsigned:
        if all(t.balance is not None for t in txns):
            apply_balance_signs(txns)
        else:
            apply_keyword_signs(txns)
            warnings.append("Amounts had no +/- sign; income vs. spending was guessed from descriptions.")
    return chronological(txns), warnings


# --------------------------------------------------------------------------- strategy 3

def _from_text(text: str) -> tuple[list[RawTransaction], list[str]]:
    txns: list[RawTransaction] = []
    for raw in text.splitlines():
        line = " ".join(raw.split())
        m = _TEXT_LINE.match(line)
        if not m:
            continue
        date = parse_date(m.group(1))
        if not date:
            continue
        nums = [parse_amount(m.group(k)) for k in ("a1", "a2", "a3") if m.group(k)]
        nums = [n for n in nums if n is not None]
        if not nums:
            continue
        balance = nums[-1] if len(nums) >= 2 else None
        amount = nums[0]
        txns.append(RawTransaction(date, m.group("desc").strip(), amount, balance))

    if not txns:
        raise StatementParseError("no text transactions")

    warnings: list[str] = []
    if any(t.amount < 0 for t in txns):
        pass  # amounts already carry signs (e.g. "500.00 Dr" or "-500.00")
    elif all(t.balance is not None for t in txns):
        opening = _OPENING_BALANCE.search(text)
        apply_balance_signs(txns, parse_amount(opening.group(2)) if opening else None)
    else:
        apply_keyword_signs(txns)
        warnings.append("Couldn't read balances from the PDF; income vs. spending was guessed from descriptions.")
    return chronological(txns), warnings
