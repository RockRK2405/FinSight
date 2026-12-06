"""Deterministic question answering, used when no LLM is configured or the LLM fails.

It covers the questions people ask most (totals, categories, merchants, biggest
expenses, subscriptions, monthly trend, savings tips), so the deployed app works
with zero API keys.
"""

from __future__ import annotations

import datetime as dt
import re
from collections import defaultdict

from ..analytics import NON_SPENDING, money, pct
from ..models import Analysis, Transaction

CATEGORY_ALIASES: dict[str, str] = {
    "food": "Food & Dining", "dining": "Food & Dining", "eating out": "Food & Dining",
    "restaurant": "Food & Dining", "restaurants": "Food & Dining", "takeout": "Food & Dining",
    "food delivery": "Food & Dining", "grocery": "Groceries", "groceries": "Groceries",
    "shopping": "Shopping", "travel": "Travel", "trips": "Travel", "flights": "Travel", "hotels": "Travel",
    "transport": "Transport", "transportation": "Transport", "commute": "Transport", "fuel": "Transport",
    "petrol": "Transport", "cabs": "Transport", "cab": "Transport", "taxi": "Transport", "rides": "Transport",
    "bills": "Bills & Utilities", "utilities": "Bills & Utilities", "utility": "Bills & Utilities",
    "entertainment": "Entertainment", "movies": "Entertainment", "streaming": "Entertainment",
    "health": "Health & Fitness", "fitness": "Health & Fitness", "medical": "Health & Fitness",
    "medicine": "Health & Fitness", "rent": "Rent & Housing", "housing": "Rent & Housing",
    "emi": "Loans & EMI", "emis": "Loans & EMI", "loan": "Loans & EMI", "loans": "Loans & EMI",
    "credit card": "Credit Card Payment", "cash": "Cash Withdrawal", "atm": "Cash Withdrawal",
    "investment": "Investments", "investments": "Investments", "invest": "Investments", "invested": "Investments",
    "sip": "Investments", "mutual fund": "Investments", "mutual funds": "Investments",
    "insurance": "Insurance", "education": "Education", "tuition": "Education",
    "fees": "Fees & Charges", "charges": "Fees & Charges", "bank charges": "Fees & Charges",
    "tax": "Taxes", "taxes": "Taxes", "donation": "Donations", "donations": "Donations", "charity": "Donations",
    "personal care": "Personal Care", "salon": "Personal Care", "grooming": "Personal Care",
    "transfers": "Transfers", "transfer": "Transfers", "salary": "Salary", "interest": "Interest & Dividends",
    "dividends": "Interest & Dividends", "refund": "Refunds & Cashback", "refunds": "Refunds & Cashback",
    "cashback": "Refunds & Cashback",
}
DISCRETIONARY = ["Food & Dining", "Shopping", "Entertainment", "Travel", "Personal Care", "Transport"]
_STOPWORDS = set("""
a about after all am an and any are as at be been before by can could did do does done for from get got had has
have how i in into is it its last me month months most much my of on or our over spend spending spent pay paid
paying payment payments cost costs the this that to total was week weeks were what when where which who why
with year you your money transaction transactions expense expenses bill bills purchase purchases buy bought
statement account bank balance card debit credit amount times time many often per each day days show list tell
give please much highest lowest biggest largest smallest top most least than more less there their them they
category categories income earn earned received savings save saved saving tips advice reduce cut budget help
""".split())


def answer_with_rules(question: str, a: Analysis) -> str:
    q = " ".join(question.lower().split())
    words = re.findall(r"[a-z0-9&']+", q)
    m = lambda v: money(v, a.currency)  # noqa: E731
    s = a.summary

    if re.match(r"^(hi|hello|hey|help|what can you do|how does this work)\b", q):
        return _capabilities()

    if re.search(r"subscription|recurring|repeat|regular payment|auto ?pay|standing", q):
        return _recurring(a, m)

    merchant_hits = _merchant_matches(words, a.transactions)
    if merchant_hits:
        return _merchant_answer(merchant_hits, a, m)

    category = _category_from(q)
    if category:
        return _category_answer(category, a, m)

    if re.search(r"categor|where .*money|breakdown|spend(ing)? the most|most money", q):
        return _category_breakdown(a, m)

    if re.search(r"(largest|biggest|highest|top|most expensive|large|big)\b.*(expense|transaction|purchase|payment|spend|debit)", q) \
            or re.search(r"(expense|transaction|purchase|payment)s?\b.*(largest|biggest|highest)", q):
        return _top_expenses(a, m)

    if re.search(r"month|trend|over time", q):
        return _monthly(a, m)

    if re.search(r"tip|advice|advise|reduce|cut|improve|save more|saving more|budget|should i|recommend", q):
        return _tips(a, m)

    if re.search(r"income|earn|salary|credited|received|inflow", q):
        lines = [f"Your total income was **{m(s.total_income)}** across {s.credit_count} credits."]
        lines += [f"- {c.category}: {m(c.total)} ({pct(c.share)})" for c in a.income_categories]
        if s.largest_income:
            lines.append(f"\nLargest credit: {m(s.largest_income.amount)} ({s.largest_income.description}, "
                         f"{_d(s.largest_income.date)}).")
        return "\n".join(lines)

    if re.search(r"balance", q):
        if s.closing_balance is None:
            return "This statement doesn't include running balances, so I can't tell your balance."
        return (f"Your balance went from **{m(s.opening_balance or 0)}** at the start of the period to "
                f"**{m(s.closing_balance)}** on {_d(s.end_date)}.")

    if re.search(r"sav(e|ed|ing|ings)|net|left over|surplus", q):
        if s.savings_rate is None:
            return f"Net cash flow was **{m(s.net_savings)}**. There was no income in this statement to compare against."
        text = (f"Net cash flow was **{m(s.net_savings)}** ({m(s.total_income)} in, {m(s.total_expense)} out), "
                f"a savings rate of **{pct(s.savings_rate)}**.")
        if s.total_invested and s.effective_savings_rate is not None:
            text += (f" You also invested **{m(s.total_invested)}**, so you kept "
                     f"**{pct(s.effective_savings_rate)}** of your income in total.")
        return text

    if re.search(r"spend|spent|expense|outflow|cost|paid|pay", q):
        top = a.expense_categories[:3]
        lines = [f"Total outflows were **{m(s.total_expense)}** across {s.debit_count} transactions "
                 f"(about {m(s.average_daily_spend)} per day)."]
        if top:
            lines.append("Biggest categories:")
            lines += [f"- {c.category}: {m(c.total)} ({pct(c.share)})" for c in top]
        return "\n".join(lines)

    return (
        f"Here's the overview: **{m(s.total_income)}** in, **{m(s.total_expense)}** out, net "
        f"**{m(s.net_savings)}** between {_d(s.start_date)} and {_d(s.end_date)}.\n\n"
        "I can answer questions about totals, categories, specific merchants, your biggest expenses, "
        "subscriptions, monthly trends and saving tips. Try *\"How much did I spend on food?\"*"
    )


# --------------------------------------------------------------------------- intents

def _d(date: dt.date) -> str:
    return date.strftime("%d %b %Y")


def _capabilities() -> str:
    return (
        "Hi! I'm your FinSight assistant. Ask me things like:\n"
        "- *How much did I spend on food?*\n"
        "- *What are my biggest expenses?*\n"
        "- *Which subscriptions am I paying for?*\n"
        "- *How much did I pay Amazon?*\n"
        "- *How can I save more money?*"
    )


def _merchant_matches(words: list[str], txns: list[Transaction]) -> list[Transaction]:
    terms = [w for w in words if len(w) >= 3 and w not in _STOPWORDS and w not in CATEGORY_ALIASES]
    if not terms:
        return []
    hits = []
    for t in txns:
        haystack = f" {t.merchant.lower()} {t.description.lower()} "
        if any(re.search(rf"\b{re.escape(term)}", haystack) for term in terms):
            hits.append(t)
    return hits


def _merchant_answer(hits: list[Transaction], a: Analysis, m) -> str:
    names = sorted({t.merchant for t in hits})
    label = names[0] if len(names) == 1 else ", ".join(names[:4]) + ("…" if len(names) > 4 else "")
    spent = sum(-t.amount for t in hits if t.amount < 0)
    received = sum(t.amount for t in hits if t.amount > 0)
    parts = []
    if spent:
        parts.append(f"You spent **{m(spent)}** on {label} across {sum(1 for t in hits if t.amount < 0)} "
                     f"transaction{'s' if len(hits) != 1 else ''}.")
    if received:
        parts.append(f"You received **{m(received)}** from {label}.")
    parts.append("")
    parts += [f"- {_d(t.date)}: {t.merchant} — {m(abs(t.amount))}{' (received)' if t.amount > 0 else ''}"
              for t in hits[-8:]]
    if len(hits) > 8:
        parts.append(f"- …and {len(hits) - 8} earlier")
    return "\n".join(parts)


def _category_from(q: str) -> str | None:
    for alias in sorted(CATEGORY_ALIASES, key=len, reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", q):
            return CATEGORY_ALIASES[alias]
    return None


def _category_answer(category: str, a: Analysis, m) -> str:
    txns = [t for t in a.transactions if t.category == category]
    if not txns:
        return f"I didn't find any **{category}** transactions in this statement."
    total = sum(abs(t.amount) for t in txns)
    is_income = txns[0].amount > 0
    totals = a.income_categories if is_income else a.expense_categories
    share = next((c.share for c in totals if c.category == category), None)
    verb = "received" if is_income else "spent"
    lines = [f"You {verb} **{m(total)}** {'from' if is_income else 'on'} **{category}** across {len(txns)} "
             f"transaction{'s' if len(txns) != 1 else ''}"
             + (f" ({pct(share)} of total {'income' if is_income else 'outflows'})." if share is not None else ".")]
    merchants: dict[str, float] = defaultdict(float)
    for t in txns:
        merchants[t.merchant] += abs(t.amount)
    if len(merchants) > 1:
        lines.append("\nBy merchant:")
        lines += [f"- {name}: {m(v)}" for name, v in sorted(merchants.items(), key=lambda x: -x[1])[:6]]
    else:
        lines.append("")
        lines += [f"- {_d(t.date)}: {t.description} — {m(abs(t.amount))}" for t in txns[-6:]]
    return "\n".join(lines)


def _category_breakdown(a: Analysis, m) -> str:
    if not a.expense_categories:
        return "There are no outgoing transactions in this statement."
    top = a.expense_categories[0]
    lines = [f"Your biggest outflow category is **{top.category}** at **{m(top.total)}** ({pct(top.share)}).", "",
             "| Category | Amount | Share |", "|---|---:|---:|"]
    lines += [f"| {c.category} | {m(c.total)} | {pct(c.share)} |" for c in a.expense_categories[:8]]
    spending = [c for c in a.expense_categories if c.category not in NON_SPENDING]
    if spending and spending[0].category != top.category:
        lines.append(f"\nExcluding transfers, investments and card payments, **{spending[0].category}** leads "
                     f"with {m(spending[0].total)}.")
    return "\n".join(lines)


def _top_expenses(a: Analysis, m) -> str:
    if not a.top_expenses:
        return "There are no outgoing transactions in this statement."
    lines = ["Your largest expenses:", ""]
    lines += [f"{i}. **{m(-t.amount)}** — {t.merchant} ({t.category}, {_d(t.date)})"
              for i, t in enumerate(a.top_expenses, 1)]
    return "\n".join(lines)


def _monthly(a: Analysis, m) -> str:
    if len(a.monthly) < 2:
        mo = a.monthly[0]
        return (f"This statement covers a single month ({mo.month}): income {m(mo.income)}, "
                f"outflows {m(mo.expense)}, net {m(mo.net)}.")
    lines = ["| Month | Income | Outflows | Net |", "|---|---:|---:|---:|"]
    lines += [f"| {mo.month} | {m(mo.income)} | {m(mo.expense)} | {m(mo.net)} |" for mo in a.monthly]
    best = max(a.monthly, key=lambda x: x.net)
    worst = max(a.monthly, key=lambda x: x.expense)
    lines.append(f"\nBest month for savings: **{best.month}** ({m(best.net)}). "
                 f"Highest spending: **{worst.month}** ({m(worst.expense)}).")
    return "\n".join(lines)


def _recurring(a: Analysis, m) -> str:
    if not a.recurring:
        return "I didn't detect any recurring payments or subscriptions in this statement."
    total = sum(r.monthly_cost for r in a.recurring)
    lines = [f"I found **{len(a.recurring)} recurring payments** costing about **{m(total)} per month**:", ""]
    lines += [f"- **{r.merchant}** — {m(r.average_amount)} ({r.frequency}), last paid {_d(r.last_date)}"
              for r in a.recurring]
    lines.append("\nCancelling even one unused subscription adds up over a year.")
    return "\n".join(lines)


def _tips(a: Analysis, m) -> str:
    s = a.summary
    months = max(s.days / 30.4, 1)
    tips = []
    by_name = {c.category: c for c in a.expense_categories}
    for cat in DISCRETIONARY:
        c = by_name.get(cat)
        if c and c.share >= 0.05:
            tips.append(f"**{cat}** is {m(c.total)} ({pct(c.share)}). Cutting it by 20% saves about "
                        f"{m(c.total * 0.2 / months)} a month.")
        if len(tips) == 3:
            break
    if a.recurring:
        tips.append(f"Review your {len(a.recurring)} recurring payments "
                    f"(≈{m(sum(r.monthly_cost for r in a.recurring))}/month) and cancel unused ones.")
    if (fees := by_name.get("Fees & Charges")):
        tips.append(f"You paid {m(fees.total)} in bank fees. Ask your bank to waive them or switch to a zero-fee account.")
    if (cash := by_name.get("Cash Withdrawal")) and cash.share >= 0.1:
        tips.append("A big share of spending is cash. Paying digitally makes it easier to track.")
    rate = s.effective_savings_rate
    if rate is not None and rate < 0.2:
        target = s.total_income * 0.2
        tips.append(f"You're keeping {pct(rate)} of income. Aim for 20% ({m(target)} for this period) by setting "
                    "up an automatic transfer to savings on payday.")
    elif rate is not None:
        tips.append(f"You're keeping {pct(rate)} of income, which is healthy. Make sure a 6-month emergency fund "
                    "is in place before increasing riskier investments.")
    if not tips:
        tips.append("Your spending looks lean already. Keep tracking monthly to catch any creep.")
    return "Here are a few ideas based on your statement:\n\n" + "\n".join(f"- {t}" for t in tips)
