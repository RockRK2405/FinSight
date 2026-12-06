# FinSight

**AI-powered bank statement analyzer.** Upload a statement (CSV, Excel or PDF) and get an instant breakdown of income, spending, subscriptions and savings, then ask questions about it in plain English.

![FinSight dashboard](docs/screenshots/dashboard-light.png)

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2Frockrk2405%2Ffinsight&project-name=finsight)

- **Next.js 16 + Tailwind** dashboard: KPI tiles, cash-flow and balance charts, category and merchant breakdowns, recurring payments, insights, and an editable transactions table.
- **FastAPI** backend running as a Vercel Python serverless function. Stateless: statements are parsed in memory and never stored.
- **AI assistant** grounded in your own transactions. Connects to [FreeLLMAPI](https://github.com/tashfeenahmed/freellmapi) or any OpenAI-compatible API (Claude also supported), and falls back to a built-in rule engine, so it works with **zero API keys**.

---

## Contents

- [Project analysis: what changed and why](#project-analysis-what-changed-and-why)
- [Features](#features)
- [Architecture](#architecture)
- [Run locally](#run-locally)
- [Deploy to Vercel](#deploy-to-vercel)
- [Configuration](#configuration)
- [API](#api)
- [Supported statement formats](#supported-statement-formats)
- [Project structure](#project-structure)
- [Testing](#testing)
- [Design notes](#design-notes)
- [Roadmap](#roadmap)

---

## Project analysis: what changed and why

FinSight started as a FastAPI + Streamlit prototype ("Bank Statement Analyzer"): upload a CSV/PDF, compute totals, store a summary in a FAISS vector store and ask a local Llama 3 (Ollama) questions. A full review found problems at every layer. The table summarises them and what v2 does instead.

### Bugs that produced wrong results or crashes

| Problem in v1 | Impact | v2 |
|---|---|---|
| PDF parser decided income vs. expense by keywords: anything containing "credit" was income | "Credit Card Payment" was counted as **income**, inflating income and savings | Direction comes from debit/credit **columns** (matched by x-position in the PDF) or the **running balance**; keywords are only a last resort |
| PDF parser expected amount and balance on *separate OCR lines* | Text PDFs (where the row is one line) parsed incorrectly | Three strategies (tables, word layout, text + balance deltas); the best result wins |
| CSV parser never mapped columns: it expected exact `amount`/`description`/`balance` keys | Real bank exports (Withdrawal/Deposit, Narration, Dr/Cr…) failed; the repo's own `test.csv` crashed with `KeyError: 'balance'` | Header detection with ~80 column-name synonyms, preamble rows, debit/credit or signed or Dr/Cr columns, newest-first ordering, Indian/European number formats |
| Each `/ask_llm` call stored the question/answer **twice** (endpoint *and* `answer_question`) and nested a prompt inside a prompt | Duplicated, bloated chat history | One clean prompt with the statement data in the system prompt |
| `rag_chain.py` called `answer_question(prompt)` without `session_id` | Dead, broken code | Removed |
| Streamlit re-sent the uploaded file to `/analyze` on every rerun (e.g. each question asked) | Slow OCR re-run on every interaction | Replaced by a Next.js app that analyzes once |
| Categorizer had 5 tiny keyword lists with substring matching | 4 of the sample PDF's 10 transactions were wrong or uncategorized (Starbucks, Gym, ATM → "Others"; card payment → income) | 30 categories, brand-first word-boundary matching, UPI/NEFT merchant extraction; every sample row is categorized correctly |
| `requirements.txt` was UTF-16 encoded | Unreadable by many tools and CI | Plain UTF-8, 6 runtime dependencies |

### Security & privacy

| Problem in v1 | v2 |
|---|---|
| **Cross-session data leak:** every session's vector store wrote to the same `vector_store/faiss_index.idx`, and the LLM read a global singleton store, so user A's finances could answer user B's questions | No server-side state at all. The browser holds the analysis and sends transactions with each request |
| Bank statements saved to `uploads/` forever, **and committed to git** (along with pickled vector stores and `__pycache__`/`.DS_Store`) | Files are parsed in memory and never written to disk; repo cleaned and `.gitignore` added |
| Path traversal: the user-supplied filename and `session_id` were joined into file paths | Nothing touches the filesystem; filenames are sanitized for display |
| `pickle.load` of vector-store files (unsafe deserialization) | Removed |
| No upload size limit; question sent as a URL query parameter | 4 MB limit (413), validated JSON bodies with length limits |
| LLM errors returned as HTTP 200 with the text "LLM Error: …" | Typed errors, automatic fallback to the rule engine with a visible note |

### Architecture & deployability

| Problem in v1 | v2 |
|---|---|
| ~150 pinned packages incl. **PyTorch, transformers, DocTR OCR, spaCy, OpenCV, FAISS, pandas** (several GB): impossible on serverless | 6 runtime packages, ~68 MB installed; the whole backend imports in ~0.3–0.7 s |
| OCR model re-loaded on every PDF upload (tens of seconds) | pdfplumber reads the PDF text layer directly (milliseconds) |
| A 90 MB embedding model and FAISS to search **six summary sentences** | The whole statement summary + transactions go into the prompt: more accurate, no model to load |
| Local-only Ollama LLM | Any OpenAI-compatible endpoint (FreeLLMAPI, OpenAI, Groq, OpenRouter, **or local Ollama**), Claude via the Anthropic API, or the built-in engine |
| In-memory sessions (lost on restart, can't scale) | Stateless API, ideal for serverless |
| No tests, empty README, empty files (`bin.py`, `mongodb_utils.py`), debug prints of full statement text | 141 tests, CI workflow, documentation, structured logging that never logs statement contents |

---

## Features

**Parsing**
- CSV (any delimiter/encoding), Excel `.xlsx`, and text-based PDFs (multi-page, password-protected supported)
- Finds the header row under bank preambles; understands Withdrawal/Deposit, Debit/Credit, signed Amount, `Dr`/`Cr` columns or suffixes, `(500.00)`, `1,23,456.78`, `1.234,56`
- Infers direction from the running balance when amounts are unsigned
- Detects currency (₹ / Rs / INR, $, €, £) and date order (DD/MM vs MM/DD)

**Analysis**
- Income, outflows, net cash flow, savings rate (including investments), average daily spend
- 30 categories with brand-aware matching (Indian and global merchants, UPI narrations)
- Monthly (or weekly, for short statements) cash flow and end-of-day balance trend
- Top merchants, largest expenses, **recurring payment detection** (weekly/monthly/quarterly/yearly, with next expected date)
- Plain-language insights: savings rate, top category, food share, bank fees, cash usage, month-over-month change

**Dashboard**
- Light and dark themes, responsive down to phone size
- Click a category or merchant to filter transactions; search, sort, paginate
- **Edit any category inline** and the whole dashboard recomputes
- Switch display currency, export categorized CSV, chart/table toggle on every chart
- Demo mode with a realistic 3-month statement

**Assistant**
- Answers questions about totals, categories, merchants, subscriptions, trends and saving ideas
- Uses an LLM when `LLM_API_KEY` is set (FreeLLMAPI or any OpenAI-compatible API; Claude also supported); otherwise a deterministic engine that handles the common questions
- If the LLM is unreachable or rate-limited, the answer comes from the built-in engine with a note saying why

![Assistant](docs/screenshots/assistant.png)

---

## Architecture

```
Browser (Next.js app, React 19, Tailwind 4, Recharts)
   │  holds the Analysis + chat history in memory (nothing persisted)
   │
   │  /api/py/*  ── next.config.ts rewrite ──►  dev:  uvicorn on :8000
   │                                            prod: Vercel Python function (api/index.py)
   ▼
FastAPI app  (finsight/api.py)
   ├── parsers/      bytes ─► RawTransaction[]   (CSV · XLSX · PDF: table / layout / text)
   ├── categorizer   description ─► category + merchant
   ├── analytics     transactions ─► Analysis (totals, monthly, daily, recurring, insights)
   └── assistant     question + transactions ─► answer
         ├── providers  Anthropic Messages API · OpenAI-compatible chat completions (httpx)
         └── rules      deterministic fallback engine
```

The API is **stateless**. `/analyze` returns the full analysis, and the browser sends transactions back to `/chat` and `/reanalyze`. Nothing needs to persist between serverless invocations, and one user's data can never reach another's.

---

## Run locally

Requirements: **Node.js 20+** and **Python 3.10+**.

```bash
git clone https://github.com/rockrk2405/finsight.git
cd finsight
npm install
pip install -r requirements-dev.txt
npm run dev
```

`npm run dev` starts both servers: Next.js on http://localhost:3000 and FastAPI on http://127.0.0.1:8000, proxied under `/api/py`. Open http://localhost:3000 and click **Try with demo data**, or upload a statement file. `samples/demo_bank_statement.pdf` (with a `.csv` copy) is a 6-page demo statement for a fictional bank, covering Sep–Nov 2026 with 140 transactions. Rebuild it with `python samples/make_demo_statement.py`.

Interactive API docs: http://localhost:3000/api/py/docs

### Connect an AI model

With [FreeLLMAPI](https://github.com/tashfeenahmed/freellmapi) running locally:

```bash
export LLM_API_KEY=freellmapi-...            # your unified key from the FreeLLMAPI dashboard
export LLM_BASE_URL=http://localhost:3001/v1
npm run dev
```

A `freellmapi-` key is recognised automatically and the model defaults to `auto`, so FreeLLMAPI's router picks a free upstream model and fails over when one is rate-limited. The chat shows which model answered (for example `FreeLLMAPI · groq/…`).

Any other OpenAI-compatible API works the same way. Set `LLM_API_KEY`, `LLM_BASE_URL` and `LLM_MODEL`. For example, a local Ollama model needs no key, like the original project:

```bash
LLM_BASE_URL=http://localhost:11434/v1 LLM_MODEL=llama3 npm run dev
```

To use Claude instead, set `ANTHROPIC_API_KEY`.

---

## Deploy to Vercel

The repo is a single Vercel project: Next.js at the root, plus a Python serverless function at `api/index.py`. `vercel.json` pins the framework and bundles the `finsight/` package into the function.

### Option A: Vercel dashboard (recommended)

1. Push this repository to GitHub.
2. Go to **vercel.com/new**, import the repository, and keep the detected **Next.js** preset. No build settings need changing.
3. *(Optional)* Under **Environment Variables**, connect an AI model. For FreeLLMAPI, set `LLM_API_KEY` to your `freellmapi-…` key and `LLM_BASE_URL` to your server's **public** URL ending in `/v1` (see below). Without these, the built-in assistant is used.
4. Click **Deploy**. Every push to the production branch redeploys automatically; other branches get preview URLs. If you change environment variables later, redeploy so they take effect.

Or use the **Deploy with Vercel** button at the top of this README.

### Using FreeLLMAPI with a Vercel deployment

FreeLLMAPI is self-hosted and listens on `localhost:3001` by default. FinSight's backend runs in Vercel's cloud, so it **cannot reach `localhost` on your computer**. Make FreeLLMAPI reachable over HTTPS first, using either:

- an always-on machine or VPS running FreeLLMAPI (for example its Docker image) behind a reverse proxy with HTTPS, or
- a tunnel such as Cloudflare Tunnel from the machine running it. A named tunnel keeps a stable URL; quick tunnels change URL on every restart.

Then set `LLM_BASE_URL=https://your-freellmapi-host/v1` in Vercel. FreeLLMAPI is protected only by its key, so keep the key in Vercel's environment variables. FinSight reads it on the server and never sends it to the browser.

If FreeLLMAPI is offline or the URL is wrong, the dashboard keeps working: the chat answers with the built-in engine and shows why. For example, it warns when `LLM_BASE_URL` still points to localhost.

### Option B: Vercel CLI

```bash
npm i -g vercel
vercel login
vercel link
vercel env add LLM_API_KEY production
vercel env add LLM_BASE_URL production
vercel deploy --prod
```

### Verify the deployment

- `https://<your-app>.vercel.app/api/py/health` should return `{"status":"ok", ...}`, with `"llm_enabled": true` and `"llm_provider": "freellmapi"` once a FreeLLMAPI key is set
- `https://<your-app>.vercel.app/api/py/docs` shows the Swagger UI

---

## Configuration

All settings are environment variables and all are optional. See [`.env.example`](.env.example).

| Variable | Default | Purpose |
|---|---|---|
| `LLM_API_KEY` | – | Key for the AI assistant. A `freellmapi-…` key selects FreeLLMAPI automatically |
| `LLM_BASE_URL` | provider default | OpenAI-compatible base URL ending in `/v1`: your FreeLLMAPI server (default `http://localhost:3001/v1`), Groq, OpenRouter, Ollama… |
| `LLM_MODEL` | `auto` for FreeLLMAPI, `gpt-4o-mini` otherwise | Model name. FreeLLMAPI also accepts router modes such as `auto:fast` or `auto:smart`, or a specific model id |
| `LLM_PROVIDER` | `auto` | `auto`, `freellmapi`, `openai` (any OpenAI-compatible API), `anthropic` or `none` |
| `ANTHROPIC_API_KEY` | – | Optional: use Claude instead |
| `ANTHROPIC_MODEL` | `claude-sonnet-5-5` | Claude model ID |
| `LLM_TIMEOUT_SECONDS` | `45` | Request timeout before falling back to the rule engine |
| `LLM_MAX_TOKENS` | `1024` | Max answer length |
| `DEFAULT_CURRENCY` | `INR` | Used when the file shows no currency |
| `MAX_UPLOAD_MB` | `4` | Upload limit (Vercel caps bodies at 4.5 MB) |
| `ALLOWED_ORIGINS` | – | Comma-separated origins, only if calling the API cross-origin |

`OPENAI_API_KEY`, `OPENAI_BASE_URL` and `OPENAI_MODEL` are still read as aliases of the `LLM_*` names.

---

## API

Base path `/api/py`. Full schemas at `/api/py/docs`.

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Status, version and which assistant is active |
| `GET` | `/categories` | Expense and income category names |
| `POST` | `/analyze` | Multipart `file` (+ optional `password`, `currency`) → `Analysis` |
| `POST` | `/reanalyze` | JSON `{transactions, currency}` → `Analysis` (after category edits) |
| `GET` | `/sample` | Demo statement `Analysis` |
| `GET` | `/sample.csv` | Demo statement as a bank-style CSV |
| `POST` | `/chat` | JSON `{question, transactions, currency, history}` → `{answer, provider, note}` |

```bash
curl -F "file=@samples/sample_statement.pdf" http://localhost:3000/api/py/analyze
```

---

## Supported statement formats

| Format | Notes |
|---|---|
| CSV / TXT | Any of `, ; \t \|`; UTF-8, UTF-16, Windows-1252. Header row can sit below account details |
| Excel `.xlsx` | First sheet with a recognizable header row. Legacy `.xls`: re-save as `.xlsx` |
| PDF | Text-based statements (what banks email or let you download). Scanned image PDFs need OCR and are rejected with a clear message |

Recognized columns include: *Date, Txn Date, Value Date, Narration, Particulars, Description, Withdrawal Amt., Deposit Amt., Debit, Credit, Amount, Dr/Cr, Type, Balance, Closing Balance, Chq./Ref.No.* and common European equivalents (*Datum, Betrag, Saldo…*).

---

## Project structure

```
api/index.py              Vercel Python entry point (exposes the FastAPI app)
finsight/                 Backend package
  api.py                  FastAPI routes
  config.py               Environment settings
  models.py               Pydantic schemas (mirrored in src/lib/types.ts)
  parsers/                normalize.py · tabular.py (CSV/XLSX) · pdf.py
  categorizer.py          Category rules + merchant extraction
  analytics.py            Aggregations, recurring detection, insights
  assistant/              context.py · providers.py · rules.py
  sample.py               Deterministic demo statement
src/
  app/                    Next.js App Router (layout, page, global theme)
  components/             Dashboard, charts, tables, chat, upload
  lib/                    API client, types, formatting
tests/                    pytest suite (parsers, categorizer, analytics, API, LLM mocks)
samples/                  Demo statements (PDF + CSV) and their generator
vercel.json               Framework + Python function config
```

---

## Testing

```bash
npm test             # 141 backend tests (pytest)
npm run lint         # ESLint (Next.js core-web-vitals + TypeScript rules)
npm run typecheck    # TypeScript
npm run build        # production build
```

The suite generates PDFs on the fly (right-aligned amounts, `Dr`/`Cr` columns, wrapped narrations, multi-page, newest-first) and mocks the Anthropic and OpenAI-compatible APIs, including the fallback when a provider fails. CI runs everything on each push (`.github/workflows/ci.yml`).

---

## Design notes

- **Charts follow one form per job:** ranked bars for categories (not a donut), grouped columns for cash flow, a single-series area for balance, and stat tiles for headline numbers. Each chart has a table view.
- **Colors:** the two series colors (blue `#257de0` / orange `#f47230`, dark-mode `#338ced` / `#e76624`) pass colorblind-separation checks in both themes. Status colors are only used with an icon and a label.
- **Savings rate** counts investments (SIPs, mutual funds) as money kept, not money spent; the net cash-flow tile shows the raw number.
- **Recurring detection** requires consistent amounts and regular gaps. Credit-card bill payments are excluded because they settle spending that is already counted.

---

## Roadmap

- OCR for scanned PDFs through a separate worker (too heavy for serverless)
- Optional accounts (e.g. Postgres/Supabase) to save statements and compare months over time
- LLM-assisted categorization for transactions the rules leave as "Other"
- Budgets and alerts per category; multi-statement merge across accounts
- Streaming chat responses

---

*FinSight provides informational analysis only and is not financial advice.*
