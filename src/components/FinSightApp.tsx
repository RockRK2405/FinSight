"use client";

import { useEffect, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { Analysis, Categories, ChatMessage, Health, Transaction } from "@/lib/types";
import { ChatPanel } from "./ChatPanel";
import { Dashboard } from "./Dashboard";
import { Header } from "./Header";
import { UploadPanel } from "./UploadPanel";

export function FinSightApp() {
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [categories, setCategories] = useState<Categories | null>(null);
  const [busy, setBusy] = useState<"upload" | "demo" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [needsPassword, setNeedsPassword] = useState(false);
  const [updating, setUpdating] = useState(false);
  const [updateError, setUpdateError] = useState<string | null>(null);
  const [chatOpen, setChatOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const requestId = useRef(0);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null));
    api.categories().then(setCategories).catch(() => setCategories(null));
  }, []);

  const load = async (kind: "upload" | "demo", run: () => Promise<Analysis>) => {
    setBusy(kind);
    setError(null);
    try {
      const result = await run();
      setAnalysis(result);
      setMessages([]);
      setNeedsPassword(false);
      window.scrollTo({ top: 0 });
    } catch (e) {
      const message = e instanceof ApiError ? e.message : "Something went wrong. Please try again.";
      setError(message);
      setNeedsPassword(/password/i.test(message));
    } finally {
      setBusy(null);
    }
  };

  const recompute = async (transactions: Transaction[], currency: string) => {
    if (!analysis) return;
    const id = ++requestId.current;
    setUpdating(true);
    setUpdateError(null);
    try {
      const result = await api.reanalyze(transactions, currency, analysis.source.filename);
      if (id !== requestId.current) return; // a newer edit superseded this one
      setAnalysis({ ...result, source: analysis.source, warnings: analysis.warnings });
    } catch (e) {
      if (id === requestId.current) setUpdateError(e instanceof ApiError ? e.message : "Couldn't update the dashboard.");
    } finally {
      if (id === requestId.current) setUpdating(false);
    }
  };

  const reset = () => {
    setAnalysis(null);
    setMessages([]);
    setChatOpen(false);
    setError(null);
    setUpdateError(null);
    window.scrollTo({ top: 0 });
  };

  return (
    <>
      <Header health={health} source={analysis?.source} summary={analysis?.summary} onReset={reset} />
      {analysis ? (
        <>
          <Dashboard
            analysis={analysis}
            categories={categories}
            updating={updating}
            updateError={updateError}
            onCategoryChange={(txn, category) => {
              const next = analysis.transactions.map((t) => (t.id === txn.id ? { ...t, category } : t));
              setAnalysis({ ...analysis, transactions: next }); // optimistic
              recompute(next, analysis.currency);
            }}
            onCurrencyChange={(currency) => recompute(analysis.transactions, currency)}
          />
          <ChatPanel
            open={chatOpen}
            onOpenChange={setChatOpen}
            transactions={analysis.transactions}
            currency={analysis.currency}
            health={health}
            messages={messages}
            onMessagesChange={setMessages}
          />
        </>
      ) : (
        <UploadPanel
          busy={busy}
          error={error}
          needsPassword={needsPassword}
          onUpload={(file, opts) => load("upload", () => api.analyze(file, opts))}
          onDemo={() => load("demo", api.sample)}
        />
      )}
    </>
  );
}
