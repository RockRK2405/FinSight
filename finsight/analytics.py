"""Turn categorized transactions into the dashboard's analysis payload."""

from __future__ import annotations

import datetime as dt
import re
import statistics
from collections import defaultdict
from typing import Iterable, Optional, Sequence

from .categorizer import EXPENSE_CATEGORIES, INCOME_CATEGORIES, categorize, extract_merchant
from .models import (
    Analysis,
    CategoryTotal,
    DailyPoint,
    Insight,
    MerchantTotal,
    MonthlyTotal,
    RecurringPayment,
    SourceInfo,
    Summary,
    Transaction,
    TransactionIn,
)
from .parsers.normalize import RawTransaction

CURRENCY_SYMBOLS = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£", "JPY": "¥", "AUD": "A$", "CAD": "C$",
                    "SGD": "S$", "AED": "AED ", "CHF": "CHF "}

# Outflows that move money you still own rather than spending it.
NON_SPENDING = {"Investments", "Transfers", "Credit Card Payment"}
_SUBSCRIPTION_HINTS = re.compile(
    r"\b(netflix|spotify|prime|hotstar|youtube|apple|icloud|gym|cult|subscription|membership|broadband|"
    r"fibernet|airtel|jio|insurance|sip|emi|rent|audible|zee5|sonyliv|jiocinema|wynk|gaana|disney|hbo|"
    r"electricity|postpaid|mobile bill|premium)\b",
    re.IGNORECASE,
)


# --------------------------------------------------------------------------- helpers

def money(value: float, currency: str) -> str:
    symbol = CURRENCY_SYMBOLS.get(currency, f"{currency} ")
    sign = "-" if value < 0 else ""
    value = abs(value)
    decimals = 0 if value >= 1000 else 2
    if currency == "INR":
        whole, _, frac = f"{value:.{decimals}f}".partition(".")
        if len(whole) > 3:
            head, tail = whole[:-3], whole[-3:]
            groups = []
            while len(head) > 2:
                groups.insert(0, head[-2:])
                head = head[:-2]
            if head:
                groups.insert(0, head)
            whole = ",".join(groups + [tail])
        text = whole + (f".{frac}" if frac else "")
    else:
        text = f"{value:,.{decimals}f}"
    return f"{sign}{symbol}{text}"


def pct(value: float) -> str:
    return f"{value * 100:.0f}%" if abs(value) >= 0.1 else f"{value * 100:.1f}%"


def _r(value: float) -> float:
    return round(value + 0.0, 2)


# --------------------------------------------------------------------------- building transactions

def build_transactions(raw: Sequence[RawTransaction]) -> list[Transaction]:
    txns = []
    for i, r in enumerate(raw):
        category, kw = categorize(r.description, r.amount)
        txns.append(Transaction(
            id=i,
            date=r.date,
            description=r.description,
            amount=_r(r.amount),
            balance=_r(r.balance) if r.balance is not None else None,
            type="credit" if r.amount > 0 else "debit",
            category=category,
            merchant=extract_merchant(r.description, kw, category),
        ))
    return txns


def transactions_from_inputs(items: Sequence[TransactionIn]) -> list[Transaction]:
    """Rebuild transactions sent by the client, keeping user-chosen categories."""
    ordered = sorted(items, key=lambda t: t.date)
    txns = []
    for i, item in enumerate(ordered):
        if item.amount == 0:
            continue
        auto_category, kw = categorize(item.description, item.amount)
        valid = EXPENSE_CATEGORIES if item.amount < 0 else INCOME_CATEGORIES
        category = item.category if item.category in valid else auto_category
        txns.append(Transaction(
            id=i,
            date=item.date,
            description=" ".join(item.description.split()) or "Transaction",
            amount=_r(item.amount),
            balance=_r(item.balance) if item.balance is not None else None,
            type="credit" if item.amount > 0 else "debit",
            category=category,
            merchant=extract_merchant(item.description, kw, category),
        ))
    return txns


# --------------------------------------------------------------------------- aggregates

def _category_totals(txns: Iterable[Transaction], total: float) -> list[CategoryTotal]:
    sums: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    for t in txns:
        sums[t.category] += abs(t.amount)
        counts[t.category] += 1
    rows = [CategoryTotal(category=c, total=_r(v), count=counts[c], share=round(v / total, 4) if total else 0.0)
            for c, v in sums.items()]
    return sorted(rows, key=lambda r: r.total, reverse=True)


def _monthly(txns: Sequence[Transaction]) -> list[MonthlyTotal]:
    income: dict[str, float] = defaultdict(float)
    expense: dict[str, float] = defaultdict(float)
    for t in txns:
        key = t.date.strftime("%Y-%m")
        if t.amount > 0:
            income[key] += t.amount
        else:
            expense[key] += -t.amount
    months = sorted(set(income) | set(expense))
    return [MonthlyTotal(month=m, income=_r(income[m]), expense=_r(expense[m]), net=_r(income[m] - expense[m]))
            for m in months]


def _daily(txns: Sequence[Transaction]) -> list[DailyPoint]:
    by_day: dict[dt.date, DailyPoint] = {}
    for t in txns:
        point = by_day.setdefault(t.date, DailyPoint(date=t.date, income=0.0, expense=0.0, balance=None))
        if t.amount > 0:
            point.income = _r(point.income + t.amount)
        else:
            point.expense = _r(point.expense - t.amount)
        if t.balance is not None:
            point.balance = t.balance  # last balance of the day (txns are chronological)
    return [by_day[d] for d in sorted(by_day)]


def _top_merchants(debits: Sequence[Transaction], limit: int = 8) -> list[MerchantTotal]:
    sums: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    cats: dict[str, str] = {}
    for t in debits:
        sums[t.merchant] += -t.amount
        counts[t.merchant] += 1
        cats.setdefault(t.merchant, t.category)
    rows = [MerchantTotal(merchant=m, category=cats[m], total=_r(v), count=counts[m]) for m, v in sums.items()]
    return sorted(rows, key=lambda r: r.total, reverse=True)[:limit]


def _frequency(gaps: list[int]) -> Optional[tuple[str, int, float]]:
    """Map a median gap in days to (label, days, multiplier-to-monthly)."""
    median = statistics.median(gaps)
    for label, low, high, days, per_month in (
        ("weekly", 5, 9, 7, 52 / 12),
        ("monthly", 25, 35, 30, 1.0),
        ("quarterly", 80, 100, 91, 1 / 3),
        ("yearly", 340, 390, 365, 1 / 12),
    ):
        if low <= median <= high and all(low * 0.6 <= g <= high * 1.4 for g in gaps):
            return label, days, per_month
    return None


def _recurring(debits: Sequence[Transaction], period_days: int) -> list[RecurringPayment]:
    groups: dict[str, list[Transaction]] = defaultdict(list)
    for t in debits:
        if t.category in {"Cash Withdrawal", "Fees & Charges", "Credit Card Payment"}:
            continue
        groups[t.merchant].append(t)

    found: list[RecurringPayment] = []
    for merchant, items in groups.items():
        amounts = [-t.amount for t in items]
        avg = sum(amounts) / len(amounts)
        last = max(t.date for t in items)
        tolerance = 1.6 if items[0].category == "Bills & Utilities" else 1.25  # utility bills vary
        consistent = max(amounts) <= min(amounts) * tolerance + 1
        if len(items) >= 2 and consistent:
            dates = sorted({t.date for t in items})
            gaps = [(b - a).days for a, b in zip(dates, dates[1:])]
            freq = _frequency(gaps) if gaps else None
            if freq and (freq[0] != "weekly" or len(items) >= 3):
                label, days, per_month = freq
                found.append(RecurringPayment(
                    merchant=merchant, category=items[0].category, average_amount=_r(avg), occurrences=len(items),
                    frequency=label, last_date=last, next_expected=last + dt.timedelta(days=days),
                    monthly_cost=_r(avg * per_month),
                ))
                continue
        if len(items) <= 2 and period_days <= 45 and all(_looks_subscription(t) for t in items):
            found.append(RecurringPayment(
                merchant=merchant, category=items[0].category, average_amount=_r(avg), occurrences=len(items),
                frequency="likely monthly", last_date=last, next_expected=last + dt.timedelta(days=30),
                monthly_cost=_r(sum(amounts) if len(items) == 1 else avg),
            ))
    return sorted(found, key=lambda r: r.monthly_cost, reverse=True)


def _looks_subscription(t: Transaction) -> bool:
    return bool(_SUBSCRIPTION_HINTS.search(f"{t.description} {t.merchant}"))


# --------------------------------------------------------------------------- insights

def _insights(summary: Summary, expense_cats: list[CategoryTotal], monthly: list[MonthlyTotal],
              recurring: list[RecurringPayment], currency: str, txn_count: int) -> list[Insight]:
    out: list[Insight] = []
    m = lambda v: money(v, currency)  # noqa: E731

    if summary.total_income > 0 and summary.effective_savings_rate is not None:
        rate = summary.effective_savings_rate
        kept = summary.net_savings + summary.total_invested
        invest_note = f" (including {m(summary.total_invested)} invested)" if summary.total_invested else ""
        if rate >= 0.3:
            out.append(Insight(kind="positive", title=f"Strong savings rate: {pct(rate)}",
                               detail=f"You kept {m(kept)} of {m(summary.total_income)} earned{invest_note}. "
                                      "Keep it up, and make sure an emergency fund is in place."))
        elif rate >= 0.1:
            out.append(Insight(kind="info", title=f"Savings rate: {pct(rate)}",
                               detail=f"You kept {m(kept)}{invest_note}. A common target is 20-30% of income."))
        elif rate >= 0:
            out.append(Insight(kind="warning", title=f"Low savings rate: {pct(rate)}",
                               detail="Less than 10% of your income was left over. Look at the biggest "
                                      "categories below for easy cuts."))
        else:
            out.append(Insight(kind="warning", title="You spent more than you earned",
                               detail=f"Outflows exceeded income by {m(-summary.net_savings)} in this period."))
    elif summary.total_income == 0 and summary.total_expense > 0:
        out.append(Insight(kind="info", title="No income in this statement",
                           detail="Only outgoing transactions were found, so savings can't be calculated."))

    spending = [c for c in expense_cats if c.category not in NON_SPENDING]
    if spending:
        top = spending[0]
        out.append(Insight(kind="info", title=f"{top.category} is your top spending category",
                           detail=f"{m(top.total)} across {top.count} transaction{'s' if top.count != 1 else ''} "
                                  f"({pct(top.share)} of all outflows)."))

    by_name = {c.category: c for c in expense_cats}
    food = by_name.get("Food & Dining")
    if food and food.share >= 0.15:
        out.append(Insight(kind="warning", title=f"Eating out takes {pct(food.share)} of outflows",
                           detail=f"{m(food.total)} on food & dining. Cooking a few more meals a week is often "
                                  "the quickest saving."))
    if recurring:
        monthly_total = sum(r.monthly_cost for r in recurring)
        names = ", ".join(r.merchant for r in recurring[:4])
        out.append(Insight(kind="info", title=f"{len(recurring)} recurring payment{'s' if len(recurring) != 1 else ''} "
                                              f"≈ {m(monthly_total)}/month",
                           detail=f"Including {names}. Cancel any you no longer use."))
    fees = by_name.get("Fees & Charges")
    if fees:
        out.append(Insight(kind="warning", title=f"{m(fees.total)} paid in bank fees & charges",
                           detail="Check for minimum-balance penalties, SMS or card fees that can be waived."))
    cash = by_name.get("Cash Withdrawal")
    if cash and cash.share >= 0.1:
        out.append(Insight(kind="info", title=f"{pct(cash.share)} of outflows were cash withdrawals",
                           detail="Cash spending can't be tracked by category. Paying digitally makes "
                                  "your spending easier to see."))
    if len(monthly) >= 2:
        prev, last = monthly[-2], monthly[-1]
        if prev.expense > 0:
            change = (last.expense - prev.expense) / prev.expense
            if abs(change) >= 0.1:
                month_name = dt.datetime.strptime(last.month, "%Y-%m").strftime("%B")
                out.append(Insight(
                    kind="warning" if change > 0 else "positive",
                    title=f"Spending {'up' if change > 0 else 'down'} {pct(abs(change))} in {month_name}",
                    detail=f"{m(last.expense)} vs {m(prev.expense)} the month before."))
    other = by_name.get("Other")
    if other and txn_count and other.count / txn_count >= 0.25:
        out.append(Insight(kind="info", title=f"{other.count} transactions couldn't be categorized",
                           detail="Click a category in the transactions table to correct it; the dashboard "
                                  "updates instantly."))
    if summary.largest_expense is not None:
        t = summary.largest_expense
        out.append(Insight(kind="info", title=f"Largest expense: {m(-t.amount)}",
                           detail=f"{t.merchant} ({t.category}) on {t.date.strftime('%d %b %Y')}."))
    return out[:7]


# --------------------------------------------------------------------------- main entry

def analyze(txns: list[Transaction], currency: str, source: SourceInfo,
            warnings: Optional[list[str]] = None) -> Analysis:
    if not txns:
        raise ValueError("No transactions to analyze")
    txns = sorted(txns, key=lambda t: t.date)
    credits = [t for t in txns if t.amount > 0]
    debits = [t for t in txns if t.amount < 0]
    total_income = _r(sum(t.amount for t in credits))
    total_expense = _r(sum(-t.amount for t in debits))
    net = _r(total_income - total_expense)
    start, end = txns[0].date, txns[-1].date
    days = (end - start).days + 1

    invested = _r(sum(-t.amount for t in debits if t.category == "Investments"))
    with_balance = [t for t in txns if t.balance is not None]
    opening = closing = None
    if with_balance:
        first = with_balance[0]
        opening = _r(first.balance - first.amount)
        closing = with_balance[-1].balance

    summary = Summary(
        total_income=total_income,
        total_expense=total_expense,
        net_savings=net,
        savings_rate=round(net / total_income, 4) if total_income > 0 else None,
        total_invested=invested,
        effective_savings_rate=round((net + invested) / total_income, 4) if total_income > 0 else None,
        transaction_count=len(txns),
        credit_count=len(credits),
        debit_count=len(debits),
        start_date=start,
        end_date=end,
        days=days,
        opening_balance=opening,
        closing_balance=closing,
        average_daily_spend=_r(total_expense / days),
        largest_expense=min(debits, key=lambda t: t.amount) if debits else None,
        largest_income=max(credits, key=lambda t: t.amount) if credits else None,
    )
    expense_cats = _category_totals(debits, total_expense)
    income_cats = _category_totals(credits, total_income)
    monthly = _monthly(txns)
    recurring = _recurring(debits, days)

    return Analysis(
        source=source,
        currency=currency,
        summary=summary,
        expense_categories=expense_cats,
        income_categories=income_cats,
        monthly=monthly,
        daily=_daily(txns),
        top_expenses=sorted(debits, key=lambda t: t.amount)[:5],
        top_merchants=_top_merchants(debits),
        recurring=recurring,
        insights=_insights(summary, expense_cats, monthly, recurring, currency, len(txns)),
        transactions=txns,
        warnings=warnings or [],
    )
