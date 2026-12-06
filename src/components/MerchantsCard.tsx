import type { MerchantTotal } from "@/lib/types";
import { money } from "@/lib/format";
import { Card, EmptyState } from "./ui";

export function MerchantsCard({
  merchants,
  currency,
  onSelect,
}: {
  merchants: MerchantTotal[];
  currency: string;
  onSelect: (merchant: string) => void;
}) {
  const max = merchants[0]?.total ?? 1;
  return (
    <Card title="Top merchants" subtitle="Where most of your money went" className="h-full">
      {merchants.length === 0 ? (
        <EmptyState>No spending found.</EmptyState>
      ) : (
        <ol className="space-y-2.5">
          {merchants.map((m, i) => (
            <li key={m.merchant}>
              <button
                type="button"
                onClick={() => onSelect(m.merchant)}
                className="w-full rounded-lg px-2 py-1 text-left transition-colors hover:bg-surface-2"
                title={`Show ${m.merchant} transactions`}
              >
                <div className="flex items-baseline gap-2 text-sm">
                  <span className="tabular w-4 shrink-0 text-xs text-ink-3">{i + 1}</span>
                  <span className="min-w-0 truncate font-medium text-ink">{m.merchant}</span>
                  <span className="hidden truncate text-xs text-ink-3 sm:inline">{m.category}</span>
                  <span className="tabular ml-auto shrink-0 font-medium text-ink">{money(m.total, currency)}</span>
                </div>
                <div className="ml-6 mt-1.5 flex items-center gap-2">
                  <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-2">
                    <span className="block h-full rounded-full bg-series-1" style={{ width: `${Math.max(2, (m.total / max) * 100)}%` }} />
                  </span>
                  <span className="tabular w-14 shrink-0 text-right text-xs text-ink-3">
                    {m.count} txn{m.count === 1 ? "" : "s"}
                  </span>
                </div>
              </button>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}
