"use client";

import { useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { DailyPoint, MonthlyTotal } from "@/lib/types";
import { compactMoney, money, monthLabel, shortDate } from "@/lib/format";
import { Card, Legend, Segmented } from "./ui";

interface Bucket {
  key: string;
  label: string;
  title: string;
  income: number;
  expense: number;
}

/** Monthly buckets when the statement spans 2+ months, otherwise weekly (Mon-Sun). */
function buckets(monthly: MonthlyTotal[], daily: DailyPoint[]): { unit: "month" | "week"; rows: Bucket[] } {
  if (monthly.length >= 2) {
    const multiYear = new Set(monthly.map((m) => m.month.slice(0, 4))).size > 1;
    return {
      unit: "month",
      rows: monthly.map((m) => ({
        key: m.month,
        label: monthLabel(m.month, multiYear),
        title: monthLabel(m.month, true),
        income: m.income,
        expense: m.expense,
      })),
    };
  }
  const weeks = new Map<string, Bucket>();
  for (const d of daily) {
    const date = new Date(`${d.date}T00:00:00Z`);
    const monday = new Date(date);
    monday.setUTCDate(date.getUTCDate() - ((date.getUTCDay() + 6) % 7));
    const key = monday.toISOString().slice(0, 10);
    const b = weeks.get(key) ?? { key, label: shortDate(key), title: `Week of ${shortDate(key)}`, income: 0, expense: 0 };
    b.income += d.income;
    b.expense += d.expense;
    weeks.set(key, b);
  }
  return { unit: "week", rows: [...weeks.values()].sort((a, b) => a.key.localeCompare(b.key)) };
}

export function CashFlowChart({ monthly, daily, currency }: { monthly: MonthlyTotal[]; daily: DailyPoint[]; currency: string }) {
  const [view, setView] = useState<"chart" | "table">("chart");
  const { unit, rows } = useMemo(() => buckets(monthly, daily), [monthly, daily]);

  return (
    <Card
      title={`Cash flow by ${unit}`}
      subtitle="Money in vs money out"
      className="h-full"
      action={
        <Segmented
          label="Cash flow view"
          value={view}
          onChange={setView}
          options={[
            { value: "chart", label: "Chart" },
            { value: "table", label: "Table" },
          ]}
        />
      }
    >
      {view === "chart" ? (
        <>
          <Legend
            items={[
              { label: "Money in", color: "var(--series-1)" },
              { label: "Money out", color: "var(--series-2)" },
            ]}
          />
          <div className="mt-3 h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={rows} barGap={2} barCategoryGap="28%" margin={{ top: 8, right: 4, left: 4, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke="var(--grid)" />
                <XAxis
                  dataKey="label"
                  tickLine={false}
                  axisLine={{ stroke: "var(--axis)" }}
                  tick={{ fill: "var(--ink-2)", fontSize: 12 }}
                />
                <YAxis
                  width={56}
                  tickLine={false}
                  axisLine={false}
                  tick={{ fill: "var(--ink-2)", fontSize: 12 }}
                  tickFormatter={(v: number) => compactMoney(v, currency)}
                />
                <Tooltip
                  cursor={{ fill: "var(--surface-2)" }}
                  content={({ active, payload }) => {
                    const b = payload?.[0]?.payload as Bucket | undefined;
                    if (!active || !b) return null;
                    return (
                      <div className="rounded-lg border border-line bg-surface px-3 py-2 text-xs shadow-lg">
                        <p className="mb-1 font-medium text-ink">{b.title}</p>
                        <p className="flex items-center gap-2 text-ink-2">
                          <span className="h-2 w-2 rounded-sm bg-series-1" /> In
                          <span className="tabular ml-auto pl-4 text-ink">{money(b.income, currency)}</span>
                        </p>
                        <p className="flex items-center gap-2 text-ink-2">
                          <span className="h-2 w-2 rounded-sm bg-series-2" /> Out
                          <span className="tabular ml-auto pl-4 text-ink">{money(b.expense, currency)}</span>
                        </p>
                        <p className="mt-1 border-t border-line pt-1 text-ink-2">
                          Net <span className="tabular float-right pl-4 font-medium text-ink">{money(b.income - b.expense, currency, { signed: true })}</span>
                        </p>
                      </div>
                    );
                  }}
                />
                <Bar dataKey="income" name="Money in" fill="var(--series-1)" radius={[4, 4, 0, 0]} maxBarSize={28} />
                <Bar dataKey="expense" name="Money out" fill="var(--series-2)" radius={[4, 4, 0, 0]} maxBarSize={28} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </>
      ) : (
        <div className="max-h-[290px] overflow-auto">
          <table className="tabular w-full text-sm">
            <thead className="sticky top-0 bg-surface text-left text-xs text-ink-2">
              <tr>
                <th className="py-2 font-medium">{unit === "month" ? "Month" : "Week"}</th>
                <th className="py-2 text-right font-medium">Money in</th>
                <th className="py-2 text-right font-medium">Money out</th>
                <th className="py-2 text-right font-medium">Net</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.key} className="border-t border-line">
                  <td className="py-2 text-ink">{r.title}</td>
                  <td className="py-2 text-right">{money(r.income, currency)}</td>
                  <td className="py-2 text-right">{money(r.expense, currency)}</td>
                  <td className={`py-2 text-right font-medium ${r.income - r.expense >= 0 ? "text-good" : "text-critical"}`}>
                    {money(r.income - r.expense, currency, { signed: true })}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
