// Mirrors finsight/models.py. Keep in sync with the FastAPI schemas.

export type TxnType = "credit" | "debit";

export interface Transaction {
  id: number;
  date: string; // YYYY-MM-DD
  description: string;
  amount: number; // positive = money in
  balance: number | null;
  type: TxnType;
  category: string;
  merchant: string;
}

export interface CategoryTotal {
  category: string;
  total: number;
  count: number;
  share: number;
}

export interface MonthlyTotal {
  month: string;
  income: number;
  expense: number;
  net: number;
}

export interface DailyPoint {
  date: string;
  income: number;
  expense: number;
  balance: number | null;
}

export interface MerchantTotal {
  merchant: string;
  category: string;
  total: number;
  count: number;
}

export interface RecurringPayment {
  merchant: string;
  category: string;
  average_amount: number;
  occurrences: number;
  frequency: "weekly" | "monthly" | "quarterly" | "yearly" | "likely monthly";
  last_date: string;
  next_expected: string | null;
  monthly_cost: number;
}

export interface Insight {
  kind: "positive" | "warning" | "info";
  title: string;
  detail: string;
}

export interface Summary {
  total_income: number;
  total_expense: number;
  net_savings: number;
  savings_rate: number | null;
  total_invested: number;
  effective_savings_rate: number | null;
  transaction_count: number;
  credit_count: number;
  debit_count: number;
  start_date: string;
  end_date: string;
  days: number;
  opening_balance: number | null;
  closing_balance: number | null;
  average_daily_spend: number;
  largest_expense: Transaction | null;
  largest_income: Transaction | null;
}

export interface SourceInfo {
  filename: string;
  file_type: "csv" | "xlsx" | "pdf" | "json" | "sample";
  parser: string;
}

export interface Analysis {
  source: SourceInfo;
  currency: string;
  summary: Summary;
  expense_categories: CategoryTotal[];
  income_categories: CategoryTotal[];
  monthly: MonthlyTotal[];
  daily: DailyPoint[];
  top_expenses: Transaction[];
  top_merchants: MerchantTotal[];
  recurring: RecurringPayment[];
  insights: Insight[];
  transactions: Transaction[];
  warnings: string[];
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  provider?: string;
  note?: string | null;
}

export interface ChatResponse {
  answer: string;
  provider: string;
  note: string | null;
}

export interface Health {
  status: string;
  version: string;
  llm_enabled: boolean;
  llm_provider: string;
  llm_model: string | null;
}

export interface Categories {
  expense: string[];
  income: string[];
}
