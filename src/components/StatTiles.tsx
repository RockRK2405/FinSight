import { ArrowDownRight, ArrowUpRight, PiggyBank, Wallet } from "lucide-react";
import type { Summary } from "@/lib/types";
import { money, pct } from "@/lib/format";

function Tile({ label, value, children, icon }: { label: string; value: string; children?: React.ReactNode; icon: React.ReactNode }) {
  return (
    <div className="rounded-2xl border border-line bg-surface p-4 shadow-[0_1px_2px_rgba(16,24,40,0.04)] sm:p-5">
      <div className="flex items-center justify-between text-sm text-ink-2">
        <span>{label}</span>
        <span className="text-ink-3">{icon}</span>
      </div>
      <div className="mt-2 text-2xl font-semibold tracking-tight text-ink sm:text-[28px]">{value}</div>
      <div className="mt-1.5 text-xs text-ink-2">{children}</div>
    </div>
  );
}

export function StatTiles({ s, currency }: { s: Summary; currency: string }) {
  const rate = s.effective_savings_rate;
  const positive = s.net_savings >= 0;
  return (
    <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
      <Tile label="Money in" value={money(s.total_income, currency)} icon={<ArrowDownRight size={16} />}>
        {s.credit_count} credit{s.credit_count === 1 ? "" : "s"}
        {s.largest_income ? ` · largest ${money(s.largest_income.amount, currency)}` : ""}
      </Tile>
      <Tile label="Money out" value={money(s.total_expense, currency)} icon={<ArrowUpRight size={16} />}>
        {s.debit_count} debits · {money(s.average_daily_spend, currency)}/day
      </Tile>
      <Tile label="Net cash flow" value={money(s.net_savings, currency, { signed: true })} icon={<Wallet size={16} />}>
        <span className={`inline-flex items-center gap-1 font-medium ${positive ? "text-good" : "text-critical"}`}>
          {positive ? <ArrowUpRight size={13} /> : <ArrowDownRight size={13} />}
          {positive ? "Surplus" : "Deficit"}
        </span>
        {s.closing_balance !== null && <span> · balance {money(s.closing_balance, currency)}</span>}
      </Tile>
      <Tile label="Savings rate" value={pct(rate)} icon={<PiggyBank size={16} />}>
        {rate !== null ? (
          <>
            <div
              className="mb-1.5 h-1.5 w-full overflow-hidden rounded-full bg-accent-soft"
              role="meter"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(Math.max(0, rate) * 100)}
              aria-label="Savings rate"
            >
              <div className="h-full rounded-full bg-series-1" style={{ width: `${Math.min(100, Math.max(0, rate * 100))}%` }} />
            </div>
            {s.total_invested > 0 ? `incl. ${money(s.total_invested, currency)} invested` : "of income kept"}
          </>
        ) : (
          "No income in this period"
        )}
      </Tile>
    </div>
  );
}
