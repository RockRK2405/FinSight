import type { Analysis, Categories, ChatMessage, ChatResponse, Health, Transaction } from "./types";

const BASE = "/api/py";

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, init);
  } catch {
    throw new ApiError("Couldn't reach the FinSight server. Check your connection and try again.", 0);
  }
  if (!res.ok) {
    let message = `Request failed (${res.status}).`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail) && body.detail[0]?.msg) message = body.detail[0].msg;
    } catch {
      if (res.status === 413) message = "That file is too large to upload (4 MB max).";
      else if (res.status >= 500) message = "The server hit an error. Please try again.";
    }
    throw new ApiError(message, res.status);
  }
  return res.json() as Promise<T>;
}

const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify(body),
});

const slim = (txns: Transaction[]) =>
  txns.map(({ date, description, amount, balance, category }) => ({ date, description, amount, balance, category }));

export const api = {
  health: () => request<Health>("/health"),
  categories: () => request<Categories>("/categories"),
  sample: () => request<Analysis>("/sample"),
  analyze: (file: File, opts: { password?: string; currency?: string } = {}) => {
    const form = new FormData();
    form.append("file", file);
    if (opts.password) form.append("password", opts.password);
    if (opts.currency) form.append("currency", opts.currency);
    return request<Analysis>("/analyze", { method: "POST", body: form });
  },
  reanalyze: (txns: Transaction[], currency: string, filename: string) =>
    request<Analysis>("/reanalyze", json({ transactions: slim(txns), currency, filename })),
  chat: (question: string, txns: Transaction[], currency: string, history: ChatMessage[]) =>
    request<ChatResponse>(
      "/chat",
      json({
        question,
        currency,
        transactions: slim(txns),
        history: history.slice(-12).map(({ role, content }) => ({ role, content: content.slice(0, 8000) })),
      }),
    ),
  sampleCsvUrl: `${BASE}/sample.csv`,
};
