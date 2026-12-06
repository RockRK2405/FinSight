import { AlertTriangle, CheckCircle2, Info } from "lucide-react";
import type { Insight } from "@/lib/types";
import { Card, EmptyState } from "./ui";

const STYLE = {
  positive: { icon: CheckCircle2, cls: "text-good bg-good-soft", label: "Good" },
  warning: { icon: AlertTriangle, cls: "text-warning bg-warning-soft", label: "Watch" },
  info: { icon: Info, cls: "text-accent bg-accent-soft", label: "Info" },
} as const;

export function InsightsCard({ insights }: { insights: Insight[] }) {
  return (
    <Card title="Insights" subtitle="What stands out in this statement" className="h-full">
      {insights.length === 0 ? (
        <EmptyState>No insights for this statement.</EmptyState>
      ) : (
        <ul className="space-y-3">
          {insights.map((i) => {
            const { icon: Icon, cls, label } = STYLE[i.kind];
            return (
              <li key={i.title} className="flex gap-3">
                <span className={`mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg ${cls}`} title={label}>
                  <Icon size={15} aria-hidden />
                  <span className="sr-only">{label}:</span>
                </span>
                <div className="min-w-0">
                  <p className="text-sm font-medium leading-snug text-ink">{i.title}</p>
                  <p className="mt-0.5 text-xs leading-relaxed text-ink-2">{i.detail}</p>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}
