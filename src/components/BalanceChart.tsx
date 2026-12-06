"use client";

import { useMemo, useState } from "react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { DailyPoint } from "@/lib/types";
import { compactMoney, longDate, money, shortDate } from "@/lib/format";
import { Card, Segmented } from "./ui";

export function BalanceChart({ daily, currency }: { daily: DailyPoint[]; currency: string }) {
  const [view, setView] = useState<"chart" | "table">("chart");
  const hasBalance = daily.some((d) => d.balance !== null);

  const rows = useMemo(() => {
    if (hasBalance) {
      return daily.filter((d) => d.balance !== null).map((d) => ({ date: d.date, value: d.balance as number }));
    }
    let running = 0;
    return daily.map((d) => {
      running += d.income - d.expense;
      return { date: d.date, value: Math.round(running * 100) / 100 };
    });
  }, [daily, hasBalance]);

  const title = hasBalance ? "Account balance" : "Cumulative cash flow";
  const subtitle = hasBalance ? "End-of-day balance" : "Running total of money in minus money out (no balance column in file)";

  return (
    <Card
      title={title}
      subtitle={subtitle}
      className="h-full"
      action={
        <Segmented
          label="Balance view"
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
        <div className="h-[284px]">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={rows} margin={{ top: 8, right: 8, left: 4, bottom: 0 }}>
              <defs>
                <linearGradient id="balanceFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="var(--series-1)" stopOpacity={0.22} />
                  <stop offset="100%" stopColor="var(--series-1)" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid vertical={false} stroke="var(--grid)" />
              <XAxis
                dataKey="date"
                tickLine={false}
                axisLine={{ stroke: "var(--axis)" }}
                tick={{ fill: "var(--ink-2)", fontSize: 12 }}
                tickFormatter={shortDate}
                minTickGap={28}
              />
              <YAxis
                width={56}
                tickLine={false}
                axisLine={false}
                tick={{ fill: "var(--ink-2)", fontSize: 12 }}
                tickFormatter={(v: number) => compactMoney(v, currency)}
                domain={["auto", "auto"]}
              />
              <Tooltip
                cursor={{ stroke: "var(--line-strong)", strokeWidth: 1 }}
                content={({ active, payload }) => {
                  const p = payload?.[0]?.payload as { date: string; value: number } | undefined;
                  if (!active || !p) return null;
                  return (
                    <div className="rounded-lg border border-line bg-surface px-3 py-2 text-xs shadow-lg">
                      <p className="text-ink-2">{longDate(p.date)}</p>
                      <p className="tabular mt-0.5 font-medium text-ink">{money(p.value, currency)}</p>
                    </div>
                  );
                }}
              />
              <Area
                type="monotone"
                dataKey="value"
                stroke="var(--series-1)"
                strokeWidth={2}
                fill="url(#balanceFill)"
                activeDot={{ r: 4, stroke: "var(--surface)", strokeWidth: 2 }}
                dot={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="max-h-[284px] overflow-auto">
          <table className="tabular w-full text-sm">
            <thead className="sticky top-0 bg-surface text-left text-xs text-ink-2">
              <tr>
                <th className="py-2 font-medium">Date</th>
                <th className="py-2 text-right font-medium">{hasBalance ? "Balance" : "Cumulative"}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.date} className="border-t border-line">
                  <td className="py-1.5 text-ink">{longDate(r.date)}</td>
                  <td className="py-1.5 text-right">{money(r.value, currency)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
