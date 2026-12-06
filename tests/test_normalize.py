import datetime as dt

import pytest

from finsight.parsers.normalize import classify_header, infer_dayfirst, parse_amount, parse_date


@pytest.mark.parametrize("raw, expected", [
    ("1,23,456.78", 123456.78),
    ("1,234.50", 1234.5),
    ("(500.00)", -500.0),
    ("500.00-", -500.0),
    ("-₹500", -500.0),
    ("Rs. 1,500", 1500.0),
    ("₹ 2,000.00", 2000.0),
    ("500.00 Cr", 500.0),
    ("500.00 Dr", -500.0),
    ("750.25DR", -750.25),
    ("1.234,56", 1234.56),
    ("12,50", 12.5),
    ("$1,000", 1000.0),
    (42, 42.0),
    (12.5, 12.5),
    ("", None),
    ("-", None),
    ("abc", None),
    (None, None),
    (float("nan"), None),
])
def test_parse_amount(raw, expected):
    assert parse_amount(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("2024-01-15", dt.date(2024, 1, 15)),
    ("15/01/2024", dt.date(2024, 1, 15)),
    ("15-01-24", dt.date(2024, 1, 15)),
    ("01-Jan-24", dt.date(2024, 1, 1)),
    ("01-Jan-2024", dt.date(2024, 1, 1)),
    ("1 Jan 2024", dt.date(2024, 1, 1)),
    ("Jan 5, 2024", dt.date(2024, 1, 5)),
    ("05 Sept 2024", dt.date(2024, 9, 5)),
    ("2024-01-15 10:30:00", dt.date(2024, 1, 15)),
    ("15/01/2024 10:30 AM", dt.date(2024, 1, 15)),
    (dt.datetime(2024, 3, 2, 9, 0), dt.date(2024, 3, 2)),
    (45306, dt.date(2024, 1, 15)),  # Excel serial
    ("Opening Balance", None),
    ("", None),
])
def test_parse_date(raw, expected):
    assert parse_date(raw) == expected


def test_parse_date_month_first():
    assert parse_date("01/15/2024", dayfirst=False) == dt.date(2024, 1, 15)
    assert parse_date("03/04/2024", dayfirst=False) == dt.date(2024, 3, 4)
    assert parse_date("03/04/2024", dayfirst=True) == dt.date(2024, 4, 3)


def test_infer_dayfirst():
    assert infer_dayfirst(["01/02/2024", "25/02/2024"]) is True
    assert infer_dayfirst(["01/02/2024", "02/25/2024"]) is False
    assert infer_dayfirst(["01/02/2024"]) is True  # ambiguous -> day-first default


@pytest.mark.parametrize("header, role", [
    ("Date", "date"), ("Txn Date", "date"), ("Transaction Date", "date"), ("Value Dt", "value_date"),
    ("Narration", "description"), ("Particulars", "description"), ("Description", "description"),
    ("Withdrawal Amt.", "debit"), ("Debit", "debit"), ("Money Out", "debit"),
    ("Deposit Amt.", "credit"), ("Credit", "credit"), ("Paid In", "credit"),
    ("Closing Balance", "balance"), ("Running Bal.", "balance"),
    ("Amount (INR)", "amount"), ("Amount", "amount"),
    ("Dr/Cr", "type"), ("Debit/Credit", "type"), ("Type", "type"),
    ("Chq./Ref.No.", "ref"), ("S.No", None), ("", None),
])
def test_classify_header(header, role):
    assert classify_header(header) == role
