const LOCALES: Record<string, string> = { INR: "en-IN", USD: "en-US", EUR: "en-IE", GBP: "en-GB" };

export const CURRENCIES = ["INR", "USD", "EUR", "GBP", "AUD", "CAD", "SGD", "AED", "JPY"] as const;

const cache = new Map<string, Intl.NumberFormat>();

function formatter(currency: string, digits: number, compact = false): Intl.NumberFormat {
  const key = `${currency}|${digits}|${compact}`;
  let f = cache.get(key);
  if (!f) {
    f = new Intl.NumberFormat(LOCALES[currency] ?? "en-US", {
      style: "currency",
      currency,
      minimumFractionDigits: compact ? 0 : digits,
      maximumFractionDigits: compact ? 1 : digits,
      notation: compact ? "compact" : "standard",
    });
    cache.set(key, f);
  }
  return f;
}

/** Full amount: 2 decimals below 1,000, whole numbers above. */
export function money(value: number, currency: string, opts: { signed?: boolean; decimals?: number } = {}): string {
  const digits = opts.decimals ?? (Math.abs(value) >= 1000 ? 0 : 2);
  const text = formatter(currency, digits).format(Math.abs(value));
  if (value < 0) return `−${text}`;
  if (opts.signed && value > 0) return `+${text}`;
  return text;
}

/** Axis/tile friendly: ₹1.2L, $12.9K. */
export function compactMoney(value: number, currency: string): string {
  const text = formatter(currency, 0, true).format(Math.abs(value));
  return value < 0 ? `−${text}` : text;
}

export function pct(value: number | null | undefined, digits?: number): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  const d = digits ?? (Math.abs(value) < 0.1 ? 1 : 0);
  return `${(value * 100).toFixed(d)}%`;
}

const parse = (iso: string) => {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, (m ?? 1) - 1, d ?? 1));
};

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function shortDate(iso: string): string {
  const d = parse(iso);
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`;
}

export function longDate(iso: string): string {
  const d = parse(iso);
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`;
}

export function monthLabel(yyyyMm: string, withYear = false): string {
  const d = parse(`${yyyyMm}-01`);
  return withYear ? `${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}` : MONTHS[d.getUTCMonth()];
}

export function toCsv(rows: (string | number | null)[][]): string {
  return rows
    .map((r) =>
      r
        .map((cell) => {
          const s = cell === null ? "" : String(cell);
          return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
        })
        .join(","),
    )
    .join("\n");
}

export function download(filename: string, text: string, type = "text/csv") {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
