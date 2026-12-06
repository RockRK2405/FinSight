"use client";

import { AlertCircle } from "lucide-react";
import { useState } from "react";
import type { Analysis, Categories, Transaction } from "@/lib/types";
import { CURRENCIES, longDate } from "@/lib/format";
import { BalanceChart } from "./BalanceChart";
import { CashFlowChart } from "./CashFlowChart";
import { CategoryBars } from "./CategoryBars";
import { InsightsCard } from "./InsightsCard";
import { MerchantsCard } from "./MerchantsCard";
import { RecurringCard } from "./RecurringCard";
import { StatTiles } from "./StatTiles";
import { TransactionsTable, type TxnFilters } from "./TransactionsTable";
import { Spinner } from "./ui";

export function Dashboard({
  analysis,
  categories,
  updating,
  updateError,
  onCategoryChange,
  onCurrencyChange,
}: {
  analysis: Analysis;
  categories: Categories | null;
  updating: boolean;
  updateError: string | null;
  onCategoryChange: (txn: Transaction, category: string) => void;
  onCurrencyChange: (currency: string) => void;
}) {
  const [filters, setFilters] = useState<TxnFilters>({ query: "", type: "all", category: "" });
  const { summary: s, currency } = analysis;

  const showTransactions = (patch: Partial<TxnFilters>) => {
    setFilters({ query: "", type: "all", category: "", ...patch });
    document.getElementById("transactions")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <main className="mx-auto max-w-7xl px-4 pb-28 pt-6 sm:px-6">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">Your money at a glance</h1>
          <p className="mt-1 text-sm text-ink-2">
            {longDate(s.start_date)} – {longDate(s.end_date)} · {s.transaction_count} transactions over {s.days} days
            {analysis.source.file_type !== "sample" && analysis.source.file_type !== "json" && (
              <span className="text-ink-3"> · read from {analysis.source.file_type.toUpperCase()}</span>
            )}
          </p>
        </div>
        <div className="flex items-center gap-3">
          {updating && (
            <span className="flex items-center gap-1.5 text-xs text-ink-2">
              <Spinner className="h-3.5 w-3.5" /> Updating…
            </span>
          )}
          <label className="flex items-center gap-2 text-sm text-ink-2">
            Currency
            <select
              value={currency}
              onChange={(e) => onCurrencyChange(e.target.value)}
              className="rounded-lg border border-line bg-surface px-2 py-1.5 text-sm text-ink"
            >
              {[...new Set([currency, ...CURRENCIES])].map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      {(analysis.warnings.length > 0 || updateError) && (
        <div className="mb-5 space-y-2">
          {[...analysis.warnings, ...(updateError ? [updateError] : [])].map((w) => (
            <p key={w} className="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning-soft px-3 py-2 text-sm text-ink">
              <AlertCircle size={16} className="mt-0.5 shrink-0 text-warning" /> {w}
            </p>
          ))}
        </div>
      )}

      {/* Hold the previous render at reduced opacity while recomputing: no layout jump. */}
      <div className={`space-y-4 transition-opacity sm:space-y-5 ${updating ? "opacity-60" : ""}`}>
        <StatTiles s={s} currency={currency} />

        <div className="grid gap-4 sm:gap-5 lg:grid-cols-5">
          <div className="lg:col-span-3">
            <CashFlowChart monthly={analysis.monthly} daily={analysis.daily} currency={currency} />
          </div>
          <div className="lg:col-span-2">
            <InsightsCard insights={analysis.insights} />
          </div>
        </div>

        <div className="grid gap-4 sm:gap-5 lg:grid-cols-2">
          <CategoryBars
            expense={analysis.expense_categories}
            income={analysis.income_categories}
            currency={currency}
            onSelect={(category) => showTransactions({ category })}
          />
          <BalanceChart daily={analysis.daily} currency={currency} />
        </div>

        <div className="grid gap-4 sm:gap-5 lg:grid-cols-2">
          <MerchantsCard
            merchants={analysis.top_merchants}
            currency={currency}
            onSelect={(merchant) => showTransactions({ query: merchant, type: "debit" })}
          />
          <RecurringCard recurring={analysis.recurring} currency={currency} />
        </div>

        <TransactionsTable
          transactions={analysis.transactions}
          currency={currency}
          categories={categories}
          filters={filters}
          onFiltersChange={setFilters}
          onCategoryChange={onCategoryChange}
          filename={analysis.source.filename}
        />
      </div>
    </main>
  );
}
