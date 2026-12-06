import datetime as dt

import pytest

from finsight.analytics import analyze, build_transactions, money, transactions_from_inputs
from finsight.models import SourceInfo, TransactionIn
from finsight.parsers.normalize import RawTransaction
from finsight.sample import sample_transactions

SRC = SourceInfo(filename="t", file_type="csv", parser="csv")


def _run(raw, currency="INR"):
    return analyze(build_transactions(raw), currency, SRC)


def test_money_formatting():
    assert money(1234567.5, "INR") == "₹12,34,568"
    assert money(950.5, "INR") == "₹950.50"
    assert money(-12345, "USD") == "-$12,345"
    assert money(10, "XYZ") == "XYZ 10.00"


def test_totals_and_savings():
    d = dt.date(2024, 1, 1)
    a = _run([
        RawTransaction(d, "Salary", 1000.0, 1500.0),
        RawTransaction(d + dt.timedelta(days=1), "Zomato", -100.0, 1400.0),
        RawTransaction(d + dt.timedelta(days=2), "Groww SIP", -200.0, 1200.0),
    ])
    s = a.summary
    assert (s.total_income, s.total_expense, s.net_savings) == (1000.0, 300.0, 700.0)
    assert s.savings_rate == pytest.approx(0.7)
    assert s.total_invested == 200.0
    assert s.effective_savings_rate == pytest.approx(0.9)
    assert s.opening_balance == 500.0 and s.closing_balance == 1200.0
    assert s.days == 3
    assert a.expense_categories[0].category == "Investments"
    assert sum(c.share for c in a.expense_categories) == pytest.approx(1.0)


def test_sample_statement_analysis():
    a = _run(sample_transactions())
    assert a.summary.transaction_count == 127
    assert [m.month for m in a.monthly] == ["2026-08", "2026-09", "2026-10"]
    recurring = {r.merchant: r for r in a.recurring}
    assert {"Netflix", "Spotify", "Cult.fit", "Airtel", "Groww", "Ramesh Kumar"} <= set(recurring)
    assert recurring["Netflix"].frequency == "monthly"
    assert recurring["Netflix"].next_expected == dt.date(2026, 11, 6)
    assert "Credit Card Bill" not in recurring  # card payments settle other spending
    assert a.insights, "insights should be generated"
    assert a.daily[-1].balance == a.summary.closing_balance
    assert len(a.top_expenses) == 5 and a.top_expenses[0].amount <= a.top_expenses[-1].amount


def test_single_month_subscriptions_are_flagged_as_likely():
    d = dt.date(2024, 1, 1)
    a = _run([RawTransaction(d, "Salary", 5000.0), RawTransaction(d + dt.timedelta(days=5), "Netflix Subscription", -649.0)])
    assert [(r.merchant, r.frequency) for r in a.recurring] == [("Netflix", "likely monthly")]


def test_overspending_insight():
    d = dt.date(2024, 1, 1)
    a = _run([RawTransaction(d, "Salary", 100.0), RawTransaction(d, "Rent", -300.0)])
    assert any("more than you earned" in i.title for i in a.insights)


def test_reanalysis_keeps_user_category_and_rejects_invalid():
    items = [
        TransactionIn(date=dt.date(2024, 1, 2), description="Mystery shop", amount=-50, category="Shopping"),
        TransactionIn(date=dt.date(2024, 1, 1), description="Zomato", amount=-20, category="Not a category"),
        TransactionIn(date=dt.date(2024, 1, 3), description="Zero", amount=0),
    ]
    txns = transactions_from_inputs(items)
    assert [t.description for t in txns] == ["Zomato", "Mystery shop"]  # sorted, zero dropped
    assert txns[0].category == "Food & Dining"  # invalid category replaced by auto
    assert txns[1].category == "Shopping"  # user choice kept
