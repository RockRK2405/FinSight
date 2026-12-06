import { CalendarClock, Repeat } from "lucide-react";
import type { RecurringPayment } from "@/lib/types";
import { money, shortDate } from "@/lib/format";
import { Card, EmptyState } from "./ui";

export function RecurringCard({ recurring, currency }: { recurring: RecurringPayment[]; currency: string }) {
  const total = recurring.reduce((sum, r) => sum + r.monthly_cost, 0);
  return (
    <Card
      title="Recurring payments"
      subtitle={recurring.length ? `≈ ${money(total, currency)} per month` : "Subscriptions, bills and EMIs"}
      className="h-full"
      action={<Repeat size={16} className="text-ink-3" />}
    >
      {recurring.length === 0 ? (
        <EmptyState>No recurring payments detected.</EmptyState>
      ) : (
        <ul className="divide-y divide-line">
          {recurring.map((r) => (
            <li key={r.merchant} className="flex items-center gap-3 py-2.5 first:pt-0 last:pb-0">
              <div className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-accent-soft text-sm font-semibold text-accent">
                {r.merchant.charAt(0).toUpperCase()}
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-ink">{r.merchant}</p>
                <p className="flex items-center gap-1 truncate text-xs text-ink-2">
                  <span>{r.frequency.charAt(0).toUpperCase() + r.frequency.slice(1)}</span>
                  {r.next_expected && (
                    <>
                      <span className="text-ink-3">·</span>
                      <CalendarClock size={12} className="shrink-0" /> next ~{shortDate(r.next_expected)}
                    </>
                  )}
                </p>
              </div>
              <div className="tabular text-right text-sm font-medium text-ink">
                {money(r.average_amount, currency)}
                <p className="text-xs font-normal text-ink-3">{r.category}</p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
