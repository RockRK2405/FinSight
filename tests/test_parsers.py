import datetime as dt
import io

import pytest

from finsight.parsers import StatementParseError, parse_statement
from finsight.sample import sample_csv, sample_transactions

from .conftest import make_pdf


def _csv(text: str):
    return parse_statement("s.csv", text.encode())


def test_simple_signed_csv():
    # The format of the original project's test.csv
    r = _csv("Date,Description,Amount\n2023-01-01,Amazon,-1200\n2023-01-02,Zomato,-500\n2023-01-03,Salary,30000\n")
    assert [t.amount for t in r.transactions] == [-1200, -500, 30000]
    assert all(t.balance is None for t in r.transactions)
    assert r.file_type == "csv"


def test_bank_csv_with_preamble_and_debit_credit_columns():
    r = parse_statement("demo.csv", sample_csv().encode())
    expected = sample_transactions()
    assert len(r.transactions) == len(expected)
    assert sum(t.amount for t in r.transactions) == pytest.approx(sum(t.amount for t in expected))
    assert r.transactions[-1].balance == pytest.approx(expected[-1].balance)
    assert r.warnings == []


def test_newest_first_is_reordered():
    r = _csv("Date,Narration,Debit,Credit,Balance\n"
             "03/02/2024,Coffee,150.00,,9850.00\n"
             "02/02/2024,Salary,,5000.00,10000.00\n"
             "01/02/2024,Rent,3000.00,,5000.00\n")
    assert [t.description for t in r.transactions] == ["Rent", "Salary", "Coffee"]
    assert [t.amount for t in r.transactions] == [-3000, 5000, -150]


def test_type_column_with_dr_cr():
    r = _csv("Txn Date,Description,Amount,Dr/Cr\n"
             "05-03-2024,UPI/ZOMATO,450.00,DR\n"
             "06-03-2024,NEFT SALARY,50000.00,CR\n")
    assert [t.amount for t in r.transactions] == [-450, 50000]
    assert r.transactions[0].date == dt.date(2024, 3, 5)


def test_semicolon_european_csv_and_currency_detection():
    r = _csv("Datum;Description;Amount;Balance\n"
             "01.03.2024;Supermarket;-1.234,50 €;8.765,50\n"
             "02.03.2024;Gehalt Salary;3.000,00 €;11.765,50\n")
    assert [t.amount for t in r.transactions] == [-1234.5, 3000.0]
    assert r.currency == "EUR"


def test_unsigned_amounts_use_running_balance():
    r = _csv("Date,Description,Amount,Balance\n"
             "2024-01-01,Opening deposit,1000.00,1000.00\n"
             "2024-01-02,Groceries,200.00,800.00\n"
             "2024-01-03,Refund from shop,50.00,850.00\n")
    assert [t.amount for t in r.transactions] == [1000.0, -200.0, 50.0]
    assert any("running balance" in w for w in r.warnings)


def test_unsigned_amounts_without_balance_use_keywords():
    r = _csv("Date,Description,Amount\n2024-01-01,Salary credit,5000\n2024-01-02,Cafe,200\n")
    assert [t.amount for t in r.transactions] == [5000, -200]
    assert r.warnings


def test_utf16_csv():
    text = "Date,Description,Amount\n2024-01-01,Café,-20\n"
    r = parse_statement("s.csv", text.encode("utf-16"))
    assert r.transactions[0].description == "Café"


def test_missing_headers_raises():
    with pytest.raises(StatementParseError, match="column headers"):
        _csv("foo,bar\n1,2\n")


def test_empty_file_raises():
    with pytest.raises(StatementParseError):
        parse_statement("s.csv", b"")


def test_legacy_xls_rejected():
    with pytest.raises(StatementParseError, match="xls"):
        parse_statement("s.xls", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100)


def test_extension_mismatch_rejected():
    with pytest.raises(StatementParseError, match="don't match"):
        parse_statement("s.pdf", b"Date,Amount\n2024-01-01,5\n")


def test_xlsx_parsing():
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["My Bank statement"])
    ws.append([])
    ws.append(["Transaction Date", "Particulars", "Withdrawals", "Deposits", "Balance"])
    ws.append([dt.datetime(2024, 5, 1), "SALARY MAY", None, 60000, 70000])
    ws.append([dt.datetime(2024, 5, 3), "SWIGGY ORDER", 450.5, None, 69549.5])
    buf = io.BytesIO()
    wb.save(buf)
    r = parse_statement("s.xlsx", buf.getvalue())
    assert r.file_type == "xlsx"
    assert [t.amount for t in r.transactions] == [60000, -450.5]
    assert r.transactions[0].date == dt.date(2024, 5, 1)


def test_sample_pdf(sample_pdf_bytes):
    r = parse_statement("sample.pdf", sample_pdf_bytes)
    assert r.file_type == "pdf"
    assert len(r.transactions) == 10
    by_desc = {t.description: t.amount for t in r.transactions}
    assert by_desc["Salary Credit"] == 3000.0
    # The old parser treated anything containing "credit" as income
    assert by_desc["Credit Card Payment"] == -500.0
    assert by_desc["Starbucks Coffee"] == -5.5
    assert r.transactions[-1].balance == 4502.51


def test_pdf_right_aligned_single_amount_column_multipage():
    header = [(800, "Date", "l:40"), (800, "Narration", "l:110"), (800, "Amount", "r:430"), (800, "Balance", "r:540")]
    page1 = header + [
        (780, "05/03/2024", "l:40"), (780, "UPI/ZOMATO/order 123", "l:110"),
        (780, "450.00 Dr", "r:430"), (780, "9,550.00", "r:540"),
        (768, "food delivery", "l:110"),  # wrapped narration
        (756, "06/03/2024", "l:40"), (756, "NEFT ACME SALARY", "l:110"),
        (756, "50,000.00 Cr", "r:430"), (756, "59,550.00", "r:540"),
        (60, "Page 1 of 2", "l:40"),
    ]
    page2 = header + [
        (780, "07/03/2024", "l:40"), (780, "ATM WDL MG ROAD", "l:110"),
        (780, "2,000.00 Dr", "r:430"), (780, "57,550.00", "r:540"),
    ]
    r = parse_statement("s.pdf", make_pdf([page1, page2]))
    assert [t.amount for t in r.transactions] == [-450.0, 50000.0, -2000.0]
    assert r.transactions[0].description == "UPI/ZOMATO/order 123 food delivery"
    assert r.transactions[-1].balance == 57550.0


def test_pdf_withdrawal_deposit_columns_newest_first():
    header = [(800, "Txn Date", "l:40"), (800, "Description", "l:110"), (800, "Withdrawal", "r:400"),
              (800, "Deposit", "r:470"), (800, "Balance", "r:550")]
    rows = header + [
        (780, "03 Apr 2024", "l:40"), (780, "Netflix", "l:110"), (780, "649.00", "r:400"), (780, "10,351.00", "r:550"),
        (765, "02 Apr 2024", "l:40"), (765, "Refund Amazon", "l:110"), (765, "1,000.00", "r:470"), (765, "11,000.00", "r:550"),
        (750, "01 Apr 2024", "l:40"), (750, "Opening deposit", "l:110"), (750, "10,000.00", "r:470"), (750, "10,000.00", "r:550"),
    ]
    r = parse_statement("s.pdf", make_pdf([rows]))
    assert [t.description for t in r.transactions] == ["Opening deposit", "Refund Amazon", "Netflix"]
    assert [t.amount for t in r.transactions] == [10000.0, 1000.0, -649.0]


def test_scanned_pdf_rejected():
    pdf = make_pdf([[]])
    with pytest.raises(StatementParseError, match="scanned"):
        parse_statement("scan.pdf", pdf)


def test_pdf_without_transactions():
    pdf = make_pdf([[(800, "Dear customer, thank you for banking with us.", "l:40")]])
    with pytest.raises(StatementParseError):
        parse_statement("letter.pdf", pdf)


@pytest.mark.parametrize("filename", ["demo_bank_statement.pdf", "demo_bank_statement.csv"])
def test_demo_statement_files_parse_exactly(filename):
    """The downloadable demo statement round-trips: every row, sign and balance."""
    import importlib.util
    import os

    from .conftest import SAMPLES

    spec = importlib.util.spec_from_file_location("make_demo_statement", os.path.join(SAMPLES, "make_demo_statement.py"))
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    truth = generator.build_transactions()

    with open(os.path.join(SAMPLES, filename), "rb") as fh:
        result = parse_statement(filename, fh.read())
    got = result.transactions
    assert len(got) == len(truth) == 140
    assert result.currency == "INR" and not result.warnings
    for t, r in zip(got, truth):
        assert (t.date, t.amount, t.balance) == (r["date"], r["amount"], r["balance"])
        assert t.description.replace(" ", "") == r["narration"].replace(" ", "")
