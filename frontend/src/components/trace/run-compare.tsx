"use client";

import { diffWords } from "diff";
import { useEffect, useMemo, useState } from "react";

import { Skeleton } from "@/components/ui/skeleton";
import { api, type Findings, type RunDetail } from "@/lib/api";
import { cn } from "@/lib/utils";
import { RunHeader } from "./trace-view";
import { TraceSteps } from "./trace-steps";

const FIELDS: [string, (f: Findings) => string][] = [
  ["Denial type", (f) => f.denial_types.join(", ") + (f.ambiguous ? " (ambiguous)" : "")],
  ["Insurer relied on", (f) => f.denial_basis_clause_ids.join(", ")],
  ["Appeal relies on", (f) => [...f.governing_clause_ids].sort().join(", ")],
  ["Missing evidence", (f) => f.missing_evidence.map((e) => e.id).sort().join(", ")],
  ["Deadline", (f) => f.appeal_deadline],
  ["Worth appealing", (f) => (f.appeal_viable ? "yes" : "no")],
  ["Contradictions", (f) => String(f.contradictions.length)],
  ["Ignored instructions", (f) => String(f.suspicious_instructions.length)],
];

function LetterDiff({ a, b }: { a: string; b: string }) {
  const parts = useMemo(() => diffWords(a, b), [a, b]);
  return (
    <div className="rounded-xl border bg-background p-4 text-sm leading-6 whitespace-pre-wrap">
      {parts.map((p, i) =>
        p.added ? (
          <ins key={i} className="bg-emerald-100 text-emerald-900 no-underline">
            {p.value}
          </ins>
        ) : p.removed ? (
          <del key={i} className="bg-red-100 text-red-900">
            {p.value}
          </del>
        ) : (
          <span key={i}>{p.value}</span>
        ),
      )}
    </div>
  );
}

export function RunCompare({ a, b }: { a: string; b: string }) {
  const [runs, setRuns] = useState<[RunDetail, RunDetail] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.run(a), api.run(b)]).then(
      ([ra, rb]) => setRuns([ra, rb]),
      (e: Error) => setError(e.message),
    );
  }, [a, b]);

  if (error) return <p className="text-sm text-destructive">{error}</p>;
  if (!runs) return <Skeleton className="h-[70vh] w-full" />;
  const [ra, rb] = runs;

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold tracking-tight">Compare runs</h1>
      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-xl border bg-background p-3">
          <div className="text-xs font-medium text-muted-foreground">A</div>
          <RunHeader run={ra} />
        </div>
        <div className="rounded-xl border bg-background p-3">
          <div className="text-xs font-medium text-muted-foreground">B</div>
          <RunHeader run={rb} />
        </div>
      </div>

      <section className="space-y-2">
        <h2 className="text-sm font-semibold">Findings</h2>
        {ra.findings && rb.findings ? (
          <div className="overflow-hidden rounded-xl border bg-background">
            <table className="w-full text-sm">
              <thead className="border-b bg-muted/50 text-left text-xs text-muted-foreground">
                <tr>
                  <th className="px-3 py-2 font-medium">Field</th>
                  <th className="px-3 py-2 font-medium">A</th>
                  <th className="px-3 py-2 font-medium">B</th>
                </tr>
              </thead>
              <tbody>
                {FIELDS.map(([label, get]) => {
                  const va = get(ra.findings!);
                  const vb = get(rb.findings!);
                  return (
                    <tr key={label} className={cn("border-b last:border-0", va !== vb && "bg-amber-50")}>
                      <td className="px-3 py-1.5 text-xs text-muted-foreground">{label}</td>
                      <td className="px-3 py-1.5 font-mono text-xs">{va}</td>
                      <td className="px-3 py-1.5 font-mono text-xs">{vb}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">One of the runs has no findings.</p>
        )}
      </section>

      {ra.letter && rb.letter && (
        <section className="space-y-2">
          <h2 className="text-sm font-semibold">Appeal letter: A → B</h2>
          <LetterDiff a={ra.letter} b={rb.letter} />
        </section>
      )}

      <section className="space-y-2">
        <h2 className="text-sm font-semibold">Steps</h2>
        <div className="grid gap-4 md:grid-cols-2">
          <TraceSteps run={ra} />
          <TraceSteps run={rb} />
        </div>
      </section>
    </div>
  );
}
