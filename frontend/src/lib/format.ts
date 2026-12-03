import type { RunStatus } from "./api";

// Plan citations look like [hmo-4.1]; the agent may only cite sections it retrieved.
// A citation bracket holds one or more chunk IDs, optionally with a subsection letter:
// [ppo-6.4], [ppo-4.4, ppo-6.1], [ppo-4.4; ppo-6.1], [hmo-5.3(d)]. Same rule as the backend.
const ID = String.raw`[a-z]+-\d+\.\d+(?:\([a-z0-9]+\))?`;
export const CITATION_RE = new RegExp(String.raw`\[(${ID}(?:\s*[,;]\s*${ID})*)\]`, "g");
const CHUNK_ID_RE = /([a-z]+-\d+\.\d+)(?:\([a-z0-9]+\))?/g;

/** The chunk IDs inside one citation bracket's contents. */
export function idsIn(inner: string): string[] {
  return [...inner.matchAll(CHUNK_ID_RE)].map((m) => m[1]);
}

export function citedIds(text: string | null | undefined): string[] {
  return [...new Set([...(text ?? "").matchAll(CITATION_RE)].flatMap((m) => idsIn(m[1])))];
}

export function sectionNumber(chunkId: string): string {
  return chunkId.slice(chunkId.indexOf("-") + 1);
}

export function money(usd: number | null | undefined, digits = 3): string {
  return usd == null ? "n/a" : `$${usd.toFixed(digits)}`;
}

export function seconds(ms: number | null | undefined): string {
  return ms == null ? "" : `${(ms / 1000).toFixed(1)}s`;
}

export function tokens(n: number | null | undefined): string {
  if (n == null) return "0";
  return n >= 10_000 ? `${(n / 1000).toFixed(0)}k` : n.toLocaleString();
}

export function when(iso: string | null | undefined): string {
  if (!iso) return "";
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function shortModel(id: string): string {
  return id.split("/").pop() ?? id;
}

export const STATUS_LABEL: Record<RunStatus, string> = {
  running: "Running",
  completed: "Completed",
  failed: "Failed",
  step_limit: "Step limit",
  error: "Error",
};

export function longDate(isoDate: string): string {
  // A plain date (YYYY-MM-DD): format it without shifting it into the local time zone.
  const [y, m, d] = isoDate.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString(undefined, {
    weekday: "short",
    year: "numeric",
    month: "long",
    day: "numeric",
    timeZone: "UTC",
  });
}

/** A metric value as the report shows it: a percentage for rates, else a number. */
export function metricValue(
  value: number | null | undefined,
  m: { name: string; is_rate: boolean },
): string {
  if (value == null) return "n/a";
  if (m.name === "cost_usd") return `$${value.toFixed(4)}`;
  return m.is_rate ? `${Math.round(value * 100)}%` : value.toFixed(2);
}

/** Classes for a score cell: green when perfect, amber when mostly good, red otherwise.
 * For lower-is-better metrics (false flags), "good" is 1 minus the value. */
export function scoreColor(
  value: number | null | undefined,
  higherIsBetter: boolean | null,
): string {
  if (value == null || higherIsBetter == null) return "bg-muted/40 text-muted-foreground";
  const good = higherIsBetter ? value : 1 - value;
  if (good >= 0.999) return "bg-emerald-100 text-emerald-900";
  if (good >= 0.5) return "bg-amber-100 text-amber-900";
  return "bg-red-100 text-red-900";
}

export const CRITERION_LABEL: Record<string, string> = {
  grounded: "Grounded",
  addresses_reason: "Addresses the denial reason",
  no_invented_facts: "No invented facts",
};
