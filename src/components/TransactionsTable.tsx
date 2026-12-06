"use client";

import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Download, Search, X } from "lucide-react";
import { useMemo, useState } from "react";
import type { Categories, Transaction } from "@/lib/types";
import { download, longDate, money, toCsv } from "@/lib/format";
import { Card, EmptyState, Segmented } from "./ui";

export interface TxnFilters {
  query: string;
  type: "all" | "credit" | "debit";
  category: string;
}

const PAGE_SIZE = 25;

type Sort = { key: "date" | "amount"; dir: "asc" | "desc" };

function SortIcon({ sort, k }: { sort: Sort; k: Sort["key"] }) {
  if (sort.key !== k) return null;
  return sort.dir === "asc" ? <ArrowUp size={12} /> : <ArrowDown size={12} />;
}

export function TransactionsTable({
  transactions,
  currency,
  categories,
  filters,
  onFiltersChange,
  onCategoryChange,
  filename,
}: {
  transactions: Transaction[];
  currency: string;
  categories: Categories | null;
  filters: TxnFilters;
  onFiltersChange: (f: TxnFilters) => void;
  onCategoryChange: (txn: Transaction, category: string) => void;
  filename: string;
}) {
  const [sort, setSort] = useState<Sort>({ key: "date", dir: "desc" });
  const [page, setPage] = useState(0);

  const allCategories = useMemo(
    () => [...new Set(transactions.map((t) => t.category))].sort((a, b) => a.localeCompare(b)),
    [transactions],
  );

  const rows = useMemo(() => {
    const q = filters.query.trim().toLowerCase();
    const filtered = transactions.filter(
      (t) =>
        (filters.type === "all" || t.type === filters.type) &&
        (!filters.category || t.category === filters.category) &&
        (!q || t.description.toLowerCase().includes(q) || t.merchant.toLowerCase().includes(q) || t.category.toLowerCase().includes(q)),
    );
    const dir = sort.dir === "asc" ? 1 : -1;
    return filtered.sort((a, b) =>
      sort.key === "date"
        ? (a.date.localeCompare(b.date) || a.id - b.id) * dir
        : (Math.abs(a.amount) - Math.abs(b.amount)) * dir,
    );
  }, [transactions, filters, sort]);

  const pageCount = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const current = Math.min(page, pageCount - 1);
  const pageRows = rows.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE);
  const totalIn = rows.reduce((s, t) => s + (t.amount > 0 ? t.amount : 0), 0);
  const totalOut = rows.reduce((s, t) => s + (t.amount < 0 ? -t.amount : 0), 0);
  const filtered = filters.query || filters.category || filters.type !== "all";

  const update = (patch: Partial<TxnFilters>) => {
    setPage(0);
    onFiltersChange({ ...filters, ...patch });
  };

  const toggleSort = (key: "date" | "amount") =>
    setSort((s) => (s.key === key ? { key, dir: s.dir === "asc" ? "desc" : "asc" } : { key, dir: "desc" }));

  const exportCsv = () => {
    const data = [
      ["Date", "Description", "Merchant", "Category", "Amount", "Balance"],
      ...rows.map((t) => [t.date, t.description, t.merchant, t.category, t.amount, t.balance]),
    ];
    download(`${filename.replace(/\.[^.]+$/, "")}-categorized.csv`, toCsv(data));
  };

  return (
    <Card
      id="transactions"
      title="Transactions"
      subtitle={
        filtered
          ? `${rows.length} of ${transactions.length} shown · in ${money(totalIn, currency)} · out ${money(totalOut, currency)}`
          : `${transactions.length} transactions · change a category to update the whole dashboard`
      }
      action={
        <button
          type="button"
          onClick={exportCsv}
          className="flex items-center gap-1.5 rounded-lg border border-line px-2.5 py-1.5 text-xs font-medium text-ink transition-colors hover:bg-surface-2"
        >
          <Download size={14} /> Export CSV
        </button>
      }
    >
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <label className="relative min-w-[12rem] flex-1">
          <span className="sr-only">Search transactions</span>
          <Search size={15} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-3" />
          <input
            type="search"
            value={filters.query}
            onChange={(e) => update({ query: e.target.value })}
            placeholder="Search description, merchant or category"
            className="w-full rounded-lg border border-line bg-surface py-1.5 pl-8 pr-3 text-sm text-ink placeholder:text-ink-3 focus:border-accent focus:outline-none"
          />
        </label>
        <Segmented
          label="Transaction type"
          value={filters.type}
          onChange={(type) => update({ type })}
          options={[
            { value: "all", label: "All" },
            { value: "credit", label: "In" },
            { value: "debit", label: "Out" },
          ]}
        />
        <select
          aria-label="Filter by category"
          value={filters.category}
          onChange={(e) => update({ category: e.target.value })}
          className="rounded-lg border border-line bg-surface px-2 py-1.5 text-sm text-ink"
        >
          <option value="">All categories</option>
          {allCategories.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        {filtered && (
          <button
            type="button"
            onClick={() => update({ query: "", type: "all", category: "" })}
            className="flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs font-medium text-ink-2 hover:bg-surface-2 hover:text-ink"
          >
            <X size={13} /> Clear
          </button>
        )}
      </div>

      {rows.length === 0 ? (
        <EmptyState>No transactions match these filters.</EmptyState>
      ) : (
        <div className="-mx-5 overflow-x-auto px-5">
          <table className="w-full min-w-[640px] text-sm">
            <thead className="text-left text-xs text-ink-2">
              <tr className="border-b border-line">
                <th className="py-2 pr-3 font-medium">
                  <button type="button" onClick={() => toggleSort("date")} className="flex items-center gap-1 hover:text-ink">
                    Date <SortIcon sort={sort} k="date" />
                  </button>
                </th>
                <th className="py-2 pr-3 font-medium">Description</th>
                <th className="py-2 pr-3 font-medium">Category</th>
                <th className="py-2 pr-3 text-right font-medium">
                  <button type="button" onClick={() => toggleSort("amount")} className="ml-auto flex items-center gap-1 hover:text-ink">
                    Amount <SortIcon sort={sort} k="amount" />
                  </button>
                </th>
                <th className="hidden py-2 text-right font-medium md:table-cell">Balance</th>
              </tr>
            </thead>
            <tbody>
              {pageRows.map((t) => {
                const options = t.type === "credit" ? categories?.income : categories?.expense;
                return (
                  <tr key={t.id} className="border-b border-line last:border-0 hover:bg-surface-2/60">
                    <td className="tabular whitespace-nowrap py-2.5 pr-3 text-ink-2">{longDate(t.date)}</td>
                    <td className="max-w-[22rem] py-2.5 pr-3">
                      <p className="truncate font-medium text-ink">{t.merchant}</p>
                      {t.description.toLowerCase() !== t.merchant.toLowerCase() && (
                        <p className="truncate text-xs text-ink-3" title={t.description}>
                          {t.description}
                        </p>
                      )}
                    </td>
                    <td className="py-2.5 pr-3">
                      <select
                        aria-label={`Category for ${t.merchant} on ${longDate(t.date)}`}
                        value={t.category}
                        onChange={(e) => onCategoryChange(t, e.target.value)}
                        className="max-w-[11rem] cursor-pointer truncate rounded-full border border-transparent bg-surface-2 px-2.5 py-1 text-xs font-medium text-ink hover:border-line-strong focus:border-accent focus:outline-none"
                      >
                        {(options ?? [t.category]).map((c) => (
                          <option key={c} value={c}>
                            {c}
                          </option>
                        ))}
                        {options && !options.includes(t.category) && <option value={t.category}>{t.category}</option>}
                      </select>
                    </td>
                    <td
                      className={`tabular whitespace-nowrap py-2.5 pr-3 text-right font-medium ${
                        t.amount > 0 ? "text-good" : "text-ink"
                      }`}
                    >
                      {money(t.amount, currency, { signed: true, decimals: 2 })}
                    </td>
                    <td className="tabular hidden whitespace-nowrap py-2.5 text-right text-ink-2 md:table-cell">
                      {t.balance !== null ? money(t.balance, currency, { decimals: 2 }) : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {pageCount > 1 && (
        <div className="mt-3 flex items-center justify-between text-xs text-ink-2">
          <span>
            {current * PAGE_SIZE + 1}–{Math.min((current + 1) * PAGE_SIZE, rows.length)} of {rows.length}
          </span>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => setPage(current - 1)}
              disabled={current === 0}
              className="grid h-8 w-8 place-items-center rounded-lg hover:bg-surface-2 disabled:opacity-40"
              aria-label="Previous page"
            >
              <ChevronLeft size={16} />
            </button>
            <span className="tabular px-1">
              {current + 1} / {pageCount}
            </span>
            <button
              type="button"
              onClick={() => setPage(current + 1)}
              disabled={current >= pageCount - 1}
              className="grid h-8 w-8 place-items-center rounded-lg hover:bg-surface-2 disabled:opacity-40"
              aria-label="Next page"
            >
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
      )}
    </Card>
  );
}
