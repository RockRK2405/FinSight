"use client";

import { useState } from "react";
import type { CategoryTotal } from "@/lib/types";
import { money, pct } from "@/lib/format";
import { Card, EmptyState, Segmented } from "./ui";

const LIMIT = 8;

/** Ranked horizontal bars in one hue: parts compared on a shared baseline (not a donut). */
export function CategoryBars({
  expense,
  income,
  currency,
  onSelect,
}: {
  expense: CategoryTotal[];
  income: CategoryTotal[];
  currency: string;
  onSelect: (category: string) => void;
}) {
  const [side, setSide] = useState<"expense" | "income">("expense");
  const [expanded, setExpanded] = useState(false);
  const rows = side === "expense" ? expense : income;
  const visible = expanded ? rows : rows.slice(0, LIMIT);
  const max = rows[0]?.total ?? 1;

  return (
    <Card
      title={side === "expense" ? "Spending by category" : "Income by category"}
      subtitle="Click a category to see its transactions"
      className="h-full"
      action={
        <Segmented
          label="Category type"
          value={side}
          onChange={(v) => {
            setSide(v);
            setExpanded(false);
          }}
          options={[
            { value: "expense", label: "Out" },
            { value: "income", label: "In" },
          ]}
        />
      }
    >
      {rows.length === 0 ? (
        <EmptyState>No {side === "expense" ? "outgoing" : "incoming"} transactions.</EmptyState>
      ) : (
        <>
          <ul className="space-y-1">
            {visible.map((c) => (
              <li key={c.category}>
                <button
                  type="button"
                  onClick={() => onSelect(c.category)}
                  className="group grid w-full grid-cols-[minmax(0,9.5rem)_1fr_auto] items-center gap-3 rounded-lg px-2 py-1.5 text-left transition-colors hover:bg-surface-2 focus-visible:bg-surface-2"
                  title={`${c.category}: ${money(c.total, currency)} · ${c.count} transactions · ${pct(c.share)}`}
                >
                  <span className="truncate text-sm text-ink">{c.category}</span>
                  <span className="h-2 overflow-hidden rounded-full bg-surface-2 group-hover:bg-line">
                    <span
                      className="block h-full rounded-full bg-series-1"
                      style={{ width: `${Math.max(2, (c.total / max) * 100)}%` }}
                    />
                  </span>
                  <span className="tabular w-[7.5rem] text-right text-sm">
                    <span className="font-medium text-ink">{money(c.total, currency)}</span>
                    <span className="ml-1.5 inline-block w-9 text-xs text-ink-3">{pct(c.share)}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
          {rows.length > LIMIT && (
            <button
              type="button"
              onClick={() => setExpanded((e) => !e)}
              className="mt-2 px-2 text-xs font-medium text-accent hover:underline"
            >
              {expanded ? "Show fewer" : `Show all ${rows.length} categories`}
            </button>
          )}
        </>
      )}
    </Card>
  );
}
