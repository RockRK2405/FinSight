"""Shared helpers that turn messy statement cells into clean values.

Bank exports disagree on almost everything: date formats, debit/credit columns
vs. a single signed amount, "Cr"/"Dr" suffixes, currency symbols, Indian digit
grouping, preamble rows before the header, newest-first ordering... The helpers
here absorb those differences so every parser yields the same `RawTransaction`.
"""

from __future__ import annotations

import datetime as dt
import math
import re
from dataclasses import dataclass
from typing import Any, Iterable, Optional, Sequence


class StatementParseError(ValueError):
    """Raised when a file cannot be turned into transactions. Message is user-facing."""


@dataclass
class RawTransaction:
    date: dt.date
    description: str
    amount: float  # positive = money in, negative = money out
    balance: Optional[float] = None


# --------------------------------------------------------------------------- amounts

_CURRENCY_TOKENS = re.compile(r"(₹|\$|€|£|¥|\bRs\.?|\bINR\b|\bUSD\b|\bEUR\b|\bGBP\b)", re.IGNORECASE)
_SUFFIX = re.compile(r"\s*(?<![A-Za-z])(CR|DR|C|D)\.?\s*$", re.IGNORECASE)
_NUMERIC = re.compile(r"^\d+(\.\d+)?$")
_EMPTY = {"", "-", "--", "—", "–", "nan", "none", "null", "n/a", "na"}


def parse_amount(value: Any) -> Optional[float]:
    """Parse a money cell. Returns None for blanks. Applies sign hints.

    Handles: "1,23,456.78", "(500.00)", "500.00-", "-₹500", "Rs. 500", "500.00 Cr",
    "1.234,56" (European), numbers already typed as int/float.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return None
        return float(value)

    s = str(value).strip()
    if s.lower() in _EMPTY:
        return None

    sign = 1.0
    suffix = _SUFFIX.search(s)
    if suffix:
        sign = -1.0 if suffix.group(1).upper().startswith("D") else 1.0
        s = s[: suffix.start()].strip()

    s = _CURRENCY_TOKENS.sub("", s).replace(" ", "").replace(" ", "")
    if s.startswith("(") and s.endswith(")"):
        sign, s = -1.0, s[1:-1]
    if s.endswith("-"):
        sign, s = -1.0, s[:-1]
    if s.startswith("-"):
        sign, s = -1.0, s[1:]
    elif s.startswith("+"):
        s = s[1:]
    s = s.strip()
    if not s:
        return None

    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):  # European: 1.234,56
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        last_group = s.rsplit(",", 1)[1]
        s = s.replace(",", ".") if len(last_group) in (1, 2) and s.count(",") == 1 else s.replace(",", "")

    if not _NUMERIC.match(s):
        return None
    return sign * float(s)


# --------------------------------------------------------------------------- dates

_TIME_SUFFIX = re.compile(r"[ T]\d{1,2}:\d{2}(:\d{2}(\.\d+)?)?\s*(AM|PM|am|pm)?(Z|[+-]\d{2}:?\d{2})?$")
_NUMERIC_DATE = re.compile(r"^(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})$")

_ISO_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d")
_NAMED_FORMATS = (
    "%d-%b-%Y", "%d-%b-%y", "%d %b %Y", "%d %b %y", "%d/%b/%Y", "%d/%b/%y",
    "%d-%B-%Y", "%d-%B-%y", "%d %B %Y", "%d %B %y", "%d%b%Y", "%d%b%y",
    "%b %d, %Y", "%b %d %Y", "%B %d, %Y", "%B %d %Y", "%d %b, %Y", "%d %B, %Y",
)
_DAYFIRST_FORMATS = ("%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%d-%m-%y", "%d/%m/%y", "%d.%m.%y")
_MONTHFIRST_FORMATS = ("%m-%d-%Y", "%m/%d/%Y", "%m.%d.%Y", "%m-%d-%y", "%m/%d/%y", "%m.%d.%y")
_EXCEL_EPOCH = dt.date(1899, 12, 30)


def parse_date(value: Any, dayfirst: bool = True) -> Optional[dt.date]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, (int, float)):
        # Excel serial date (roughly years 1954-2119)
        if 20000 <= value <= 80000:
            return _EXCEL_EPOCH + dt.timedelta(days=int(value))
        return None

    s = " ".join(str(value).strip().split())
    if not s or len(s) > 40:
        return None
    s = _TIME_SUFFIX.sub("", s).strip()
    s = s.replace("Sept", "Sep").replace("sept", "sep")

    numeric_order = _DAYFIRST_FORMATS + _MONTHFIRST_FORMATS if dayfirst else _MONTHFIRST_FORMATS + _DAYFIRST_FORMATS
    for fmt in _ISO_FORMATS + _NAMED_FORMATS + numeric_order:
        try:
            parsed = dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
        if 1970 <= parsed.year <= 2100:
            return parsed
    return None


def infer_dayfirst(values: Iterable[Any]) -> bool:
    """Look at a whole date column to decide between DD/MM and MM/DD."""
    for v in values:
        m = _NUMERIC_DATE.match(str(v).strip().split(" ")[0]) if isinstance(v, str) else None
        if not m:
            continue
        first, second = int(m.group(1)), int(m.group(2))
        if first > 12 >= second:
            return True
        if second > 12 >= first:
            return False
    return True  # Most bank statements worldwide (and all Indian ones) are day-first


# --------------------------------------------------------------------------- headers

def _norm_header(cell: Any) -> str:
    text = re.sub(r"[^a-z0-9]+", " ", str(cell or "").lower()).strip()
    return f" {text} "


def _has(text: str, *words: str) -> bool:
    return any(f" {w} " in text for w in words)


def classify_header(cell: Any) -> Optional[str]:
    """Map a header cell to a column role, or None if it is irrelevant."""
    h = _norm_header(cell)
    if h.strip() == "":
        return None
    debit_words = ("debit", "debits", "withdrawal", "withdrawals", "dr", "money out", "paid out", "outflow", "outgoing", "spent")
    credit_words = ("credit", "credits", "deposit", "deposits", "cr", "money in", "paid in", "inflow", "incoming", "received")
    is_debit, is_credit = _has(h, *debit_words), _has(h, *credit_words)
    if (is_debit and is_credit) or _has(h, "type", "txn type", "transaction type", "dr cr", "cr dr"):
        return "type"
    if "balance" in h or _has(h, "bal", "saldo", "solde", "kontostand"):
        return "balance"
    if is_debit:
        return "debit"
    if is_credit:
        return "credit"
    if _has(h, "value date", "value dt", "val date"):
        return "value_date"
    if _has(h, "date", "dt", "posted", "posting date", "txn date", "tran date", "datum", "fecha",
            "buchungstag", "data"):
        return "date"
    if _has(h, "description", "narration", "particulars", "details", "remarks", "memo", "payee",
            "merchant", "transaction details", "transaction remarks", "name", "info", "notes",
            "verwendungszweck", "concepto", "libelle", "omschrijving", "beschreibung"):
        return "description"
    if _has(h, "amount", "amt", "value", "transaction amount", "sum", "betrag", "importe", "montant",
            "bedrag", "importo"):
        return "amount"
    if _has(h, "ref", "reference", "chq", "cheque", "check", "utr", "ref no", "instrument"):
        return "ref"
    return None


@dataclass
class ColumnMap:
    date: int
    description: Optional[int] = None
    amount: Optional[int] = None
    debit: Optional[int] = None
    credit: Optional[int] = None
    balance: Optional[int] = None
    type: Optional[int] = None
    ref: Optional[int] = None


def detect_columns(header: Sequence[Any]) -> Optional[ColumnMap]:
    roles: dict[str, int] = {}
    for idx, cell in enumerate(header):
        role = classify_header(cell)
        if role and role not in roles:
            roles[role] = idx
    date_idx = roles.get("date", roles.get("value_date"))
    if date_idx is None:
        return None
    if not any(r in roles for r in ("amount", "debit", "credit")):
        return None
    return ColumnMap(
        date=date_idx,
        description=roles.get("description"),
        amount=roles.get("amount"),
        debit=roles.get("debit"),
        credit=roles.get("credit"),
        balance=roles.get("balance"),
        type=roles.get("type"),
        ref=roles.get("ref"),
    )


def find_header(rows: Sequence[Sequence[Any]], scan_limit: int = 40) -> tuple[int, ColumnMap]:
    for i, row in enumerate(rows[:scan_limit]):
        cmap = detect_columns(row)
        if cmap:
            return i, cmap
    raise StatementParseError(
        "Couldn't find the column headers. The file needs a header row with at least a "
        "date column and an amount (or debit/credit) column."
    )


# --------------------------------------------------------------------------- rows

_DEBIT_TYPES = {"dr", "d", "debit", "withdrawal", "db", "out", "dr.", "debit card", "payment", "purchase", "expense"}
_CREDIT_TYPES = {"cr", "c", "credit", "deposit", "in", "cr.", "income", "refund"}
_INCOME_HINTS = re.compile(r"\b(salary|payroll|refund|cashback|interest|dividend|deposit|credited|received|reversal|neft cr|imps cr|upi cr)\b", re.I)


def _cell(row: Sequence[Any], idx: Optional[int]) -> Any:
    if idx is None or idx >= len(row):
        return None
    return row[idx]


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and math.isnan(value):
        return ""
    return " ".join(str(value).split())


def rows_to_transactions(rows: Sequence[Sequence[Any]]) -> tuple[list[RawTransaction], list[str]]:
    """Convert tabular rows (header somewhere near the top) into transactions."""
    header_idx, cmap = find_header(rows)
    body = [r for r in rows[header_idx + 1:] if any(_clean_text(c) for c in r)]
    dayfirst = infer_dayfirst(_cell(r, cmap.date) for r in body)
    warnings: list[str] = []

    txns: list[RawTransaction] = []
    unsigned = True  # single amount column with no sign information at all
    for row in body:
        date = parse_date(_cell(row, cmap.date), dayfirst=dayfirst)
        if date is None:
            continue  # repeated headers, opening-balance lines, footers...
        description = _clean_text(_cell(row, cmap.description)) or _clean_text(_cell(row, cmap.ref)) or "Transaction"

        if cmap.debit is not None or cmap.credit is not None:
            debit = parse_amount(_cell(row, cmap.debit))
            credit = parse_amount(_cell(row, cmap.credit))
            if debit is None and credit is None:
                amt = parse_amount(_cell(row, cmap.amount)) if cmap.amount is not None else None
                if amt is None:
                    continue
                amount = amt
            else:
                amount = abs(credit or 0.0) - abs(debit or 0.0)
            unsigned = False
        else:
            amt = parse_amount(_cell(row, cmap.amount))
            if amt is None:
                continue
            kind = _clean_text(_cell(row, cmap.type)).lower()
            if kind in _DEBIT_TYPES or kind.startswith("debit") or kind.startswith("withdraw"):
                amount, unsigned = -abs(amt), False
            elif kind in _CREDIT_TYPES or kind.startswith("credit") or kind.startswith("deposit"):
                amount, unsigned = abs(amt), False
            else:
                amount = amt
                if amt < 0:
                    unsigned = False

        if amount == 0:
            continue
        txns.append(RawTransaction(date, description, amount, parse_amount(_cell(row, cmap.balance))))

    if not txns:
        raise StatementParseError("Found the column headers but no rows with a valid date and amount.")

    if unsigned and cmap.amount is not None and len(txns) > 1:
        if all(t.balance is not None for t in txns):
            apply_balance_signs(txns)
            warnings.append("Amounts had no +/- sign; direction was inferred from the running balance.")
        else:
            apply_keyword_signs(txns)
            warnings.append(
                "Amounts had no +/- sign or debit/credit columns; income was guessed from descriptions "
                "(salary, refund, interest...). Everything else was treated as spending."
            )
    return chronological(txns), warnings


def apply_balance_signs(txns: list[RawTransaction], opening_balance: Optional[float] = None) -> None:
    """Fix the sign of each amount using consecutive balances (in statement order)."""
    ordered = txns if not _is_descending(txns) else list(reversed(txns))
    prev = opening_balance
    for t in ordered:
        if t.balance is None:
            prev = None
            continue
        magnitude = abs(t.amount)
        if prev is not None:
            delta = round(t.balance - prev, 2)
            if math.isclose(abs(delta), magnitude, abs_tol=0.011):
                t.amount = magnitude if delta > 0 else -magnitude
            elif not _INCOME_HINTS.search(t.description):
                t.amount = -magnitude
        else:
            t.amount = magnitude if _INCOME_HINTS.search(t.description) else -magnitude
        prev = t.balance


def apply_keyword_signs(txns: list[RawTransaction]) -> None:
    """Last resort when nothing in the file says which way money moved."""
    for t in txns:
        t.amount = abs(t.amount) if _INCOME_HINTS.search(t.description) else -abs(t.amount)


def _is_descending(txns: Sequence[RawTransaction]) -> bool:
    return len(txns) > 1 and txns[0].date > txns[-1].date


def chronological(txns: list[RawTransaction]) -> list[RawTransaction]:
    """Statements are often newest-first; return oldest-first, keeping same-day order sensible."""
    if _is_descending(txns):
        txns = list(reversed(txns))
    return sorted(txns, key=lambda t: t.date)  # sort is stable


def detect_currency(text: str, default: str) -> str:
    sample = text[:20000]
    checks = (
        ("INR", r"₹|\bRs\.?\s?\d|\bINR\b"),
        ("USD", r"\$\s?\d|\bUSD\b"),
        ("EUR", r"€|\bEUR\b"),
        ("GBP", r"£|\bGBP\b"),
    )
    for code, pattern in checks:
        if re.search(pattern, sample):
            return code
    return default
