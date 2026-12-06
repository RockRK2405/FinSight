"use client";

import { Bot, MessageCircle, RotateCcw, Send, Sparkles, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { api, ApiError } from "@/lib/api";
import type { ChatMessage, Health, Transaction } from "@/lib/types";
import { aiLabel } from "./Header";

const SUGGESTIONS = [
  "Where does most of my money go?",
  "What are my biggest expenses?",
  "Which subscriptions am I paying for?",
  "How much did I spend on food?",
  "How can I save more money?",
  "Show my monthly trend",
];

function providerLabel(provider?: string) {
  if (!provider) return null;
  if (provider === "rules") return "Built-in engine";
  // "name:model", where the model id may itself contain ":" (e.g. "auto:fast").
  const i = provider.indexOf(":");
  const name = i < 0 ? provider : provider.slice(0, i);
  const model = i < 0 ? "" : provider.slice(i + 1);
  if (name === "anthropic") return `Claude · ${model}`;
  if (name === "freellmapi") return model && model !== "auto" ? `FreeLLMAPI · ${model}` : "FreeLLMAPI";
  return model || name;
}

export function ChatPanel({
  open,
  onOpenChange,
  transactions,
  currency,
  health,
  messages,
  onMessagesChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  transactions: Transaction[];
  currency: string;
  health: Health | null;
  messages: ChatMessage[];
  onMessagesChange: (messages: ChatMessage[]) => void;
}) {
  const [input, setInput] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const textarea = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" });
  }, [messages, pending]);

  useEffect(() => {
    if (open) textarea.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onOpenChange(false);
    if (open) window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onOpenChange]);

  const ask = async (question: string) => {
    const q = question.trim();
    if (!q || pending) return;
    const history = messages;
    const next: ChatMessage[] = [...history, { role: "user", content: q }];
    onMessagesChange(next);
    setInput("");
    setError(null);
    setPending(true);
    try {
      const res = await api.chat(q, transactions, currency, history);
      onMessagesChange([...next, { role: "assistant", content: res.answer, provider: res.provider, note: res.note }]);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
      onMessagesChange(history);
      setInput(q);
    } finally {
      setPending(false);
    }
  };

  return (
    <>
      {!open && (
        <button
          type="button"
          onClick={() => onOpenChange(true)}
          className="fixed bottom-5 right-5 z-40 flex items-center gap-2 rounded-full bg-btn px-4 py-3 text-sm font-medium text-white shadow-[0_10px_30px_rgba(31,111,214,0.35)] transition-transform hover:-translate-y-0.5 hover:bg-btn-hover"
        >
          <MessageCircle size={18} /> Ask FinSight
        </button>
      )}

      <div
        className={`fixed inset-0 z-40 bg-black/20 transition-opacity sm:hidden ${open ? "opacity-100" : "pointer-events-none opacity-0"}`}
        onClick={() => onOpenChange(false)}
        aria-hidden
      />
      <aside
        role="dialog"
        aria-label="FinSight assistant"
        aria-hidden={!open}
        inert={!open}
        className={`fixed inset-y-0 right-0 z-50 flex w-full flex-col border-l border-line bg-surface shadow-2xl transition-transform duration-200 sm:w-[420px] ${
          open ? "translate-x-0" : "translate-x-full"
        }`}
      >
        <header className="flex items-center gap-3 border-b border-line px-4 py-3">
          <div className="grid h-9 w-9 place-items-center rounded-xl bg-accent-soft text-accent">
            <Bot size={19} />
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold text-ink">FinSight assistant</p>
            <p className="flex items-center gap-1 text-xs text-ink-2">
              <Sparkles size={11} /> {aiLabel(health)} · answers from your statement only
            </p>
          </div>
          {messages.length > 0 && (
            <button
              type="button"
              onClick={() => {
                onMessagesChange([]);
                setError(null);
              }}
              className="grid h-8 w-8 place-items-center rounded-lg text-ink-2 hover:bg-surface-2 hover:text-ink"
              title="Clear conversation"
              aria-label="Clear conversation"
            >
              <RotateCcw size={16} />
            </button>
          )}
          <button
            type="button"
            onClick={() => onOpenChange(false)}
            className="grid h-8 w-8 place-items-center rounded-lg text-ink-2 hover:bg-surface-2 hover:text-ink"
            aria-label="Close assistant"
          >
            <X size={18} />
          </button>
        </header>

        <div ref={scroller} className="flex-1 space-y-4 overflow-y-auto px-4 py-4" aria-live="polite">
          {messages.length === 0 && (
            <div className="pt-6 text-center">
              <div className="mx-auto grid h-12 w-12 place-items-center rounded-2xl bg-accent-soft text-accent">
                <Sparkles size={22} />
              </div>
              <p className="mt-3 font-medium text-ink">Ask about your money</p>
              <p className="mx-auto mt-1 max-w-[18rem] text-sm text-ink-2">
                Totals, categories, specific merchants, subscriptions or ideas to save more.
              </p>
              {!health?.llm_enabled && health && (
                <p className="mx-auto mt-3 max-w-[20rem] rounded-lg bg-surface-2 px-3 py-2 text-xs text-ink-2">
                  Running the built-in engine. Set <code>LLM_API_KEY</code> on the server to connect an AI model (FreeLLMAPI or any OpenAI-compatible API).
                </p>
              )}
            </div>
          )}

          {messages.map((m, i) =>
            m.role === "user" ? (
              <div key={i} className="flex justify-end">
                <p className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-btn px-3.5 py-2 text-sm text-white">{m.content}</p>
              </div>
            ) : (
              <div key={i} className="flex gap-2.5">
                <div className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-accent-soft text-accent">
                  <Bot size={15} />
                </div>
                <div className="min-w-0 max-w-[88%]">
                  <div className="prose-chat rounded-2xl rounded-tl-md bg-surface-2 px-3.5 py-2.5 text-sm leading-relaxed text-ink">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{m.content}</ReactMarkdown>
                  </div>
                  <p className="mt-1 px-1 text-[11px] text-ink-3">
                    {providerLabel(m.provider)}
                    {m.note && <span className="block text-warning">{m.note}</span>}
                  </p>
                </div>
              </div>
            ),
          )}

          {pending && (
            <div className="flex gap-2.5">
              <div className="grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-accent-soft text-accent">
                <Bot size={15} />
              </div>
              <div className="flex items-center gap-1 rounded-2xl rounded-tl-md bg-surface-2 px-4 py-3" aria-label="Thinking">
                {[0, 1, 2].map((d) => (
                  <span key={d} className="h-1.5 w-1.5 animate-bounce rounded-full bg-ink-3" style={{ animationDelay: `${d * 120}ms` }} />
                ))}
              </div>
            </div>
          )}

          {error && (
            <p role="alert" className="rounded-lg bg-critical-soft px-3 py-2 text-sm text-critical">
              {error}
            </p>
          )}
        </div>

        {(messages.length === 0 || messages.length < 6) && (
          <div className="flex gap-2 overflow-x-auto px-4 pb-2">
            {SUGGESTIONS.filter((s) => !messages.some((m) => m.content === s))
              .slice(0, 4)
              .map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => ask(s)}
                  disabled={pending}
                  className="shrink-0 rounded-full border border-line bg-surface px-3 py-1.5 text-xs text-ink-2 transition-colors hover:border-accent hover:text-ink disabled:opacity-50"
                >
                  {s}
                </button>
              ))}
          </div>
        )}

        <form
          className="border-t border-line p-3"
          onSubmit={(e) => {
            e.preventDefault();
            ask(input);
          }}
        >
          <div className="flex items-end gap-2 rounded-xl border border-line bg-surface px-3 py-2 focus-within:border-accent">
            <textarea
              ref={textarea}
              rows={1}
              value={input}
              maxLength={1000}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  ask(input);
                }
              }}
              placeholder="Ask a question about your statement…"
              className="max-h-32 min-h-[24px] flex-1 resize-none bg-transparent text-sm text-ink placeholder:text-ink-3 focus:outline-none"
              aria-label="Your question"
            />
            <button
              type="submit"
              disabled={!input.trim() || pending}
              className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-btn text-white transition-colors hover:bg-btn-hover disabled:opacity-40"
              aria-label="Send"
            >
              <Send size={15} />
            </button>
          </div>
          <p className="mt-1.5 px-1 text-[11px] text-ink-3">Not financial advice. Double-check important numbers.</p>
        </form>
      </aside>
    </>
  );
}
