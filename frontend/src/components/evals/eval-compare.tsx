"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Skeleton } from "@/components/ui/skeleton";
import { api, type EvalComparison, type EvalSummary } from "@/lib/api";
import { metricValue, money, shortModel, when } from "@/lib/format";
import { cn } from "@/lib/utils";

function Side({ label, e }: { label: string; e: EvalSummary }) {
  return (
    <div className="rounded-xl border bg-background p-3 text-sm">
      <div className="text-xs font-medium text-muted-foreground">{label}</div>
      <Link href={`/evals/${e.id}`} className="font-medium hover:underline">
        {e.name}
      </Link>
      <div className="text-xs text-muted-foreground">
        {shortModel(e.model)} · {e.n_cases} × {e.repeats} · {money(e.total_cost_usd, 2)} ·{" "}
        {when(e.created_at)}
      </div>
      <div className="font-mono text-[11px] text-muted-foreground">
        git {e.git_sha} · prompt {e.prompt_hash} · labels {e.labels_hash}
      </div>
    </div>
  );
}

const DIRECTION_CLASS = {
  better: "text-emerald-700",
  worse: "text-red-700",
  same: "text-muted-foreground",
} as const;

export function EvalCompare({ a, b }: { a: string; b: string }) {
  const [data, setData] = useState<EvalComparison | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.compareEvals(a, b).then(setData, (e: Error) => setError(e.message));
  }, [a, b]);

  if (error) return <p className="text-sm text-destructive">{error}</p>;
  if (!data) return <Skeleton className="h-[60vh] w-full" />;

  const changes = data.case_changes;
  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <h1 className="text-xl font-semibold tracking-tight">Compare evals</h1>
      <div className="grid gap-3 md:grid-cols-2">
        <Side label="A (baseline)" e={data.a} />
        <Side label="B" e={data.b} />
      </div>
      {data.a.labels_hash !== data.b.labels_hash && (
        <p className="rounded-lg border border-amber-300 bg-amber-50 p-2 text-xs text-amber-900">
          The two evals were last scored against different labels. Re-score both with `uv run
          appeal-agent eval score` so the comparison is like for like.
        </p>
      )}

      <div className="overflow-hidden rounded-xl border bg-background">
        <table className="w-full text-sm">
          <thead className="border-b bg-muted/50 text-left text-xs text-muted-foreground">
            <tr>
              <th className="px-3 py-2 font-medium">Metric</th>
              <th className="px-3 py-2 text-right font-medium">A</th>
              <th className="px-3 py-2 text-right font-medium">B</th>
              <th className="px-3 py-2 text-right font-medium">Change</th>
            </tr>
          </thead>
          <tbody>
            {data.metrics.map((m) => (
              <tr key={m.name} className="border-b last:border-0">
                <td className="px-3 py-1.5 font-mono text-xs" title={m.description}>
                  {m.name}
                </td>
                <td className="px-3 py-1.5 text-right tabular-nums">{metricValue(m.a, m)}</td>
                <td className="px-3 py-1.5 text-right tabular-nums">{metricValue(m.b, m)}</td>
                <td
                  className={cn(
                    "px-3 py-1.5 text-right tabular-nums",
                    m.direction && DIRECTION_CLASS[m.direction],
                  )}
                >
                  {m.delta == null
                    ? ""
                    : m.is_rate
                      ? `${m.delta > 0 ? "+" : ""}${Math.round(m.delta * 100)} pts`
                      : `${m.delta > 0 ? "+" : ""}${m.delta.toFixed(m.name === "cost_usd" ? 4 : 2)}`}
                  {m.direction === "better" || m.direction === "worse" ? ` ${m.direction}` : ""}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div>
        <h2 className="mb-1 text-sm font-semibold">Case-level changes</h2>
        <p className="mb-2 text-xs text-muted-foreground">
          Quality metrics whose mean across passes moved for a case.
        </p>
        {data.a.heldout || data.b.heldout ? (
          <p className="text-sm text-muted-foreground">
            Hidden: a held-out eval shows only its metrics.
          </p>
        ) : changes.length === 0 ? (
          <p className="text-sm text-muted-foreground">No case-level changes.</p>
        ) : (
          <div className="overflow-hidden rounded-xl border bg-background">
            <table className="w-full text-sm">
              <tbody>
                {changes.map((c) => (
                  <tr key={`${c.case_id}-${c.metric}`} className="border-b last:border-0">
                    <td className="px-3 py-1.5 font-mono text-xs">{c.case_id}</td>
                    <td className="px-3 py-1.5 font-mono text-xs">{c.metric}</td>
                    <td className="px-3 py-1.5 text-right tabular-nums">
                      {Math.round(c.a * 100)}% → {Math.round(c.b * 100)}%
                    </td>
                    <td className={cn("px-3 py-1.5 text-right", DIRECTION_CLASS[c.direction])}>
                      {c.direction}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
