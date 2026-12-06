"use client";

import { BookOpen, FileText, RotateCcw, Sparkles } from "lucide-react";
import type { Health, SourceInfo, Summary } from "@/lib/types";
import { longDate } from "@/lib/format";
import { ThemeToggle } from "./ThemeToggle";

export function Logo() {
  return (
    <span className="flex items-center gap-2">
      <svg viewBox="0 0 64 64" className="h-7 w-7" aria-hidden>
        <rect width="64" height="64" rx="14" fill="var(--accent)" />
        <path d="M14 44 L26 30 L35 38 L50 20" fill="none" stroke="#fff" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="50" cy="20" r="4.5" fill="#fff" />
      </svg>
      <span className="text-[17px] font-semibold tracking-tight text-ink">FinSight</span>
    </span>
  );
}

export function aiLabel(health: Health | null): string {
  if (!health) return "Checking AI…";
  if (!health.llm_enabled) return "Built-in assistant";
  if (health.llm_provider === "anthropic") return "Claude AI";
  if (health.llm_provider === "freellmapi") return "FreeLLMAPI";
  return health.llm_model ?? "AI assistant";
}

export function Header({
  health,
  source,
  summary,
  onReset,
}: {
  health: Health | null;
  source?: SourceInfo;
  summary?: Summary;
  onReset?: () => void;
}) {
  return (
    <header className="sticky top-0 z-30 border-b border-line bg-page/85 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-7xl items-center gap-3 px-4 sm:px-6">
        <button type="button" onClick={onReset} className="shrink-0" aria-label="FinSight home">
          <Logo />
        </button>
        {source && summary && (
          <div className="ml-2 hidden min-w-0 items-center gap-2 rounded-lg border border-line bg-surface px-2.5 py-1 text-xs text-ink-2 md:flex">
            <FileText size={14} className="shrink-0" />
            <span className="truncate font-medium text-ink">{source.filename}</span>
            <span className="text-ink-3">·</span>
            <span className="whitespace-nowrap">
              {longDate(summary.start_date)} – {longDate(summary.end_date)}
            </span>
          </div>
        )}
        <div className="ml-auto flex items-center gap-1">
          <span
            className="mr-1 hidden items-center gap-1.5 rounded-full border border-line bg-surface px-2.5 py-1 text-xs text-ink-2 sm:flex"
            title={health?.llm_model ? `Model: ${health.llm_model}` : "Rule-based assistant (no LLM key configured)"}
          >
            <Sparkles size={13} className="text-accent" />
            {aiLabel(health)}
          </span>
          <a
            href="/api/py/docs"
            target="_blank"
            rel="noreferrer"
            className="grid h-9 w-9 place-items-center rounded-lg text-ink-2 transition-colors hover:bg-surface-2 hover:text-ink"
            title="API documentation"
            aria-label="API documentation"
          >
            <BookOpen size={18} />
          </a>
          <ThemeToggle />
          {source && onReset && (
            <button
              type="button"
              onClick={onReset}
              className="ml-1 flex items-center gap-1.5 rounded-lg bg-btn px-3 py-1.5 text-sm font-medium text-white transition-colors hover:bg-btn-hover"
            >
              <RotateCcw size={14} />
              <span className="hidden sm:inline">New statement</span>
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
