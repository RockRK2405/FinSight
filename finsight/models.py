"""Pydantic schemas shared by the parsers, analytics engine and API."""

from __future__ import annotations

import datetime as dt
from typing import Literal, Optional

from pydantic import BaseModel, Field

TxnType = Literal["credit", "debit"]


class Transaction(BaseModel):
    """A single categorized statement line. Positive amounts are money in."""

    id: int
    date: dt.date
    description: str
    amount: float
    balance: Optional[float] = None
    type: TxnType
    category: str
    merchant: str


class TransactionIn(BaseModel):
    """A transaction sent back by the client (e.g. after editing a category)."""

    date: dt.date
    description: str = Field(max_length=500)
    amount: float
    balance: Optional[float] = None
    category: Optional[str] = Field(default=None, max_length=60)


class CategoryTotal(BaseModel):
    category: str
    total: float
    count: int
    share: float = Field(description="Fraction (0-1) of total income or expense")


class MonthlyTotal(BaseModel):
    month: str = Field(description="YYYY-MM")
    income: float
    expense: float
    net: float


class DailyPoint(BaseModel):
    date: dt.date
    income: float
    expense: float
    balance: Optional[float] = None


class MerchantTotal(BaseModel):
    merchant: str
    category: str
    total: float
    count: int


class RecurringPayment(BaseModel):
    merchant: str
    category: str
    average_amount: float
    occurrences: int
    frequency: Literal["weekly", "monthly", "quarterly", "yearly", "likely monthly"]
    last_date: dt.date
    next_expected: Optional[dt.date] = None
    monthly_cost: float


class Insight(BaseModel):
    kind: Literal["positive", "warning", "info"]
    title: str
    detail: str


class Summary(BaseModel):
    total_income: float
    total_expense: float
    net_savings: float
    savings_rate: Optional[float] = Field(None, description="Net cash flow / income (0-1)")
    total_invested: float = Field(0.0, description="Outflows categorized as Investments")
    effective_savings_rate: Optional[float] = Field(
        None, description="(Net cash flow + investments) / income: money kept rather than spent")
    transaction_count: int
    credit_count: int
    debit_count: int
    start_date: dt.date
    end_date: dt.date
    days: int
    opening_balance: Optional[float] = None
    closing_balance: Optional[float] = None
    average_daily_spend: float
    largest_expense: Optional[Transaction] = None
    largest_income: Optional[Transaction] = None


class SourceInfo(BaseModel):
    filename: str
    file_type: Literal["csv", "xlsx", "pdf", "json", "sample"]
    parser: str = Field(description="Which extraction strategy succeeded")


class Analysis(BaseModel):
    source: SourceInfo
    currency: str
    summary: Summary
    expense_categories: list[CategoryTotal]
    income_categories: list[CategoryTotal]
    monthly: list[MonthlyTotal]
    daily: list[DailyPoint]
    top_expenses: list[Transaction]
    top_merchants: list[MerchantTotal]
    recurring: list[RecurringPayment]
    insights: list[Insight]
    transactions: list[Transaction]
    warnings: list[str] = Field(default_factory=list)


class ReanalyzeRequest(BaseModel):
    transactions: list[TransactionIn] = Field(min_length=1, max_length=5000)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    filename: str = Field(default="edited statement", max_length=200)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    transactions: list[TransactionIn] = Field(min_length=1, max_length=5000)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    history: list[ChatMessage] = Field(default_factory=list, max_length=40)


class ChatResponse(BaseModel):
    answer: str
    provider: str = Field(description="'rules' or '<provider>:<model>'")
    note: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    version: str
    llm_enabled: bool
    llm_provider: str
    llm_model: Optional[str] = None
