"use client";

import { GitCompareIcon } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { api, type EvalSummary } from "@/lib/api";
import { money, shortModel, when } from "@/lib/format";

export function EvalList() {
  const router = useRouter();
  const [evals, setEvals] = useState<EvalSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [picked, setPicked] = useState<string[]>([]);

  useEffect(() => {
    api.evals().then(setEvals, (e: Error) => setError(e.message));
  }, []);

  function toggle(id: string) {
    // Keep at most two, in click order: the first is A (before), the second B (after).
    setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id].slice(-2)));
  }

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Evals</h1>
          <p className="text-sm text-muted-foreground">
            Each eval runs every case several times and scores the runs against the labels. Pick two
            to compare (the first is the baseline).
          </p>
        </div>
        <Button
          disabled={picked.length !== 2}
          onClick={() => router.push(`/evals/compare?a=${picked[0]}&b=${picked[1]}`)}
        >
          <GitCompareIcon />
          Compare {picked.length}/2
        </Button>
      </div>

      {error && <p className="text-sm text-destructive">{error}</p>}
      <div className="overflow-hidden rounded-xl border bg-background">
        <table className="w-full text-sm">
          <thead className="border-b bg-muted/50 text-left text-xs text-muted-foreground">
            <tr>
              <th className="w-8 px-3 py-2" />
              <th className="px-3 py-2 font-medium">Eval</th>
              <th className="px-3 py-2 font-medium">Model</th>
              <th className="px-3 py-2 text-right font-medium">Cases × passes</th>
              <th className="px-3 py-2 text-right font-medium">Cost</th>
              <th className="px-3 py-2 font-medium">Run</th>
            </tr>
          </thead>
          <tbody>
            {!evals && !error && (
              <tr>
                <td colSpan={6} className="p-3">
                  <Skeleton className="h-5 w-full" />
                </td>
              </tr>
            )}
            {evals?.map((e) => (
              <tr key={e.id} className="border-b last:border-0 hover:bg-muted/40">
                <td className="px-3 py-2">
                  <input
                    type="checkbox"
                    aria-label={`Select ${e.id} to compare`}
                    checked={picked.includes(e.id)}
                    onChange={() => toggle(e.id)}
                  />
                </td>
                <td className="px-3 py-2">
                  <Link href={`/evals/${e.id}`} className="font-medium hover:underline">
                    {e.name}
                  </Link>
                  {e.heldout && (
                    <Badge variant="outline" className="ml-2 h-4 px-1 text-[10px]">
                      held-out
                    </Badge>
                  )}
                  <div className="font-mono text-[11px] text-muted-foreground">{e.id}</div>
                </td>
                <td className="px-3 py-2">{shortModel(e.model)}</td>
                <td className="px-3 py-2 text-right tabular-nums">
                  {e.n_cases} × {e.repeats}
                </td>
                <td className="px-3 py-2 text-right tabular-nums">{money(e.total_cost_usd, 2)}</td>
                <td className="px-3 py-2 text-muted-foreground">{when(e.created_at)}</td>
              </tr>
            ))}
            {evals?.length === 0 && (
              <tr>
                <td colSpan={6} className="p-6 text-center text-muted-foreground">
                  No evals yet. Run one with `uv run appeal-agent eval run --name baseline`.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
