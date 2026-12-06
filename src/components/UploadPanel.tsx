"use client";

import { Bot, Download, FileSpreadsheet, Lock, PieChart, ShieldCheck, Sparkles, UploadCloud } from "lucide-react";
import { useRef, useState } from "react";
import { api } from "@/lib/api";
import { CURRENCIES } from "@/lib/format";
import { Spinner } from "./ui";

const ACCEPT = ".csv,.pdf,.xlsx,.txt,text/csv,application/pdf,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

export function UploadPanel({
  busy,
  error,
  needsPassword,
  onUpload,
  onDemo,
}: {
  busy: "upload" | "demo" | null;
  error: string | null;
  needsPassword: boolean;
  onUpload: (file: File, opts: { password?: string; currency?: string }) => void;
  onDemo: () => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [currency, setCurrency] = useState("");

  const submit = (f: File | null = file) => {
    if (!f) return;
    setFile(f);
    onUpload(f, { password: password || undefined, currency: currency || undefined });
  };

  const passwordVisible = needsPassword || showPassword;

  return (
    <main className="mx-auto max-w-5xl px-4 pb-20 pt-12 sm:px-6 sm:pt-16">
      <div className="mx-auto max-w-2xl text-center">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-3 py-1 text-xs font-medium text-ink-2">
          <Sparkles size={13} className="text-accent" /> AI-powered statement analysis
        </span>
        <h1 className="mt-5 text-balance text-4xl font-semibold tracking-tight text-ink sm:text-5xl">
          Understand your money <span className="whitespace-nowrap text-accent">in seconds</span>
        </h1>
        <p className="mt-4 text-base leading-relaxed text-ink-2 sm:text-lg">
          Upload a bank statement and get an instant breakdown of income, spending, subscriptions and savings,
          then ask questions about it in plain English.
        </p>
      </div>

      <div className="mx-auto mt-10 max-w-2xl rounded-2xl border border-line bg-surface p-3 shadow-[0_8px_30px_rgba(16,24,40,0.06)]">
        <div
          role="button"
          tabIndex={0}
          aria-label="Upload a bank statement"
          onClick={() => !busy && input.current?.click()}
          onKeyDown={(e) => {
            if ((e.key === "Enter" || e.key === " ") && !busy) {
              e.preventDefault();
              input.current?.click();
            }
          }}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            const f = e.dataTransfer.files?.[0];
            if (f && !busy) submit(f);
          }}
          className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-12 text-center transition-colors ${
            dragging ? "border-accent bg-accent-soft" : "border-line-strong hover:border-accent hover:bg-surface-2"
          } ${busy ? "pointer-events-none opacity-70" : ""}`}
        >
          {busy === "upload" ? (
            <>
              <Spinner className="h-9 w-9 text-accent" />
              <p className="mt-4 font-medium text-ink">Analyzing {file?.name ?? "statement"}…</p>
              <p className="mt-1 text-sm text-ink-2">Reading transactions and categorizing spending</p>
            </>
          ) : (
            <>
              <div className="grid h-14 w-14 place-items-center rounded-2xl bg-accent-soft text-accent">
                <UploadCloud size={28} />
              </div>
              <p className="mt-4 font-medium text-ink">
                Drop your statement here, or <span className="text-accent underline-offset-2 hover:underline">browse</span>
              </p>
              <p className="mt-1 text-sm text-ink-2">CSV, Excel (.xlsx) or PDF · up to 4 MB</p>
            </>
          )}
          <input
            ref={input}
            type="file"
            accept={ACCEPT}
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0] ?? null;
              e.target.value = "";
              if (f) submit(f);
            }}
          />
        </div>

        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 px-2 pb-1 pt-3 text-sm">
          <label className="flex items-center gap-2 text-ink-2">
            Currency
            <select
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
              className="rounded-md border border-line bg-surface px-2 py-1 text-ink"
            >
              <option value="">Auto-detect</option>
              {CURRENCIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>
          {!passwordVisible && (
            <button type="button" onClick={() => setShowPassword(true)} className="flex items-center gap-1.5 text-ink-2 hover:text-ink">
              <Lock size={14} /> PDF has a password?
            </button>
          )}
          {passwordVisible && (
            <form
              className="flex items-center gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                submit();
              }}
            >
              <Lock size={14} className="text-ink-2" />
              <input
                type="password"
                autoComplete="off"
                autoFocus={needsPassword}
                placeholder="PDF password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-40 rounded-md border border-line bg-surface px-2 py-1 text-ink placeholder:text-ink-3"
              />
              {needsPassword && file && (
                <button type="submit" className="rounded-md bg-btn px-2.5 py-1 font-medium text-white hover:bg-btn-hover">
                  Unlock
                </button>
              )}
            </form>
          )}
        </div>

        {error && (
          <div role="alert" className="mx-2 mb-2 mt-2 rounded-lg border border-critical/30 bg-critical-soft px-3 py-2 text-sm text-critical">
            {error}
          </div>
        )}
      </div>

      <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
        <button
          type="button"
          onClick={onDemo}
          disabled={busy !== null}
          className="flex items-center gap-2 rounded-xl bg-btn px-4 py-2.5 text-sm font-medium text-white shadow-sm transition-colors hover:bg-btn-hover disabled:opacity-60"
        >
          {busy === "demo" ? <Spinner /> : <PieChart size={16} />} Try with demo data
        </button>
        <a
          href={api.sampleCsvUrl}
          className="flex items-center gap-2 rounded-xl border border-line bg-surface px-4 py-2.5 text-sm font-medium text-ink transition-colors hover:bg-surface-2"
        >
          <Download size={16} /> Download sample CSV
        </a>
      </div>

      <div className="mt-16 grid gap-4 sm:grid-cols-3">
        {[
          {
            icon: FileSpreadsheet,
            title: "Reads real bank exports",
            body: "Handles debit/credit columns, Cr/Dr markers, Indian digit grouping, multi-page PDFs and newest-first statements.",
          },
          {
            icon: PieChart,
            title: "Smart categories & insights",
            body: "25+ categories, merchant detection for UPI narrations, recurring-payment tracking and savings insights.",
          },
          {
            icon: Bot,
            title: "Ask anything",
            body: "Chat with an AI assistant grounded in your own transactions: “How much did I spend on Swiggy?”",
          },
        ].map(({ icon: Icon, title, body }) => (
          <div key={title} className="rounded-2xl border border-line bg-surface p-5">
            <div className="grid h-9 w-9 place-items-center rounded-lg bg-accent-soft text-accent">
              <Icon size={18} />
            </div>
            <h3 className="mt-3 font-semibold text-ink">{title}</h3>
            <p className="mt-1 text-sm leading-relaxed text-ink-2">{body}</p>
          </div>
        ))}
      </div>

      <p className="mt-10 flex items-center justify-center gap-2 text-center text-xs text-ink-3">
        <ShieldCheck size={14} /> Statements are processed in memory and never stored. Refreshing the page clears everything.
      </p>
    </main>
  );
}
