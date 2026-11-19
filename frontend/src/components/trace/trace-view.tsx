"use client";

import { GitCompareIcon } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Markdown } from "@/components/workspace/markdown";
import { api, type RunContext, type RunDetail, type RunSummary } from "@/lib/api";
import { money, seconds, shortModel, tokens, when } from "@/lib/format";
import { TraceSteps } from "./trace-steps";

export function RunHeader({ run }: { run: RunDetail }) {
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-2">
        <Link href={`/cases/${run.case_id}`} className="font-mono text-sm font-semibold hover:underline">
          {run.case_id}
        </Link>
        <StatusBadge status={run.status} />
        <span className="text-sm">{shortModel(run.model)}</span>
        <span className="font-mono text-[11px] text-muted-foreground">{run.id}</span>
      </div>
      <p className="text-xs text-muted-foreground tabular-nums">
        {when(run.started_at)} · {run.llm_calls} LLM calls · {tokens(run.prompt_tokens)} in (
        {tokens(run.cached_tokens)} cached) / {tokens(run.completion_tokens)} out ·{" "}
        {money(run.cost_usd, 4)} · {seconds(run.latency_ms)} model time
      </p>
      {run.error && <p className="text-xs text-destructive">{run.error}</p>}
      <div className="flex flex-wrap gap-1">
        {run.loaded_skills.map((s) => (
          <Badge key={s} variant="outline" className="text-[11px]">
            {s}
          </Badge>
        ))}
      </div>
    </div>
  );
}

export function TraceView({ runId }: { runId: string }) {
  const router = useRouter();
  const [run, setRun] = useState<RunDetail | null>(null);
  const [ctx, setCtx] = useState<RunContext | null>(null);
  const [siblings, setSiblings] = useState<RunSummary[]>([]);
  const [other, setOther] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.run(runId).then(
      (r) => {
        setRun(r);
        api.caseRuns(r.case_id).then((rs) => setSiblings(rs.filter((x) => x.id !== runId)), () => {});
      },
      (e: Error) => setError(e.message),
    );
    api.runContext(runId).then(setCtx, () => {});
  }, [runId]);

  if (error) return <p className="text-sm text-destructive">{error}</p>;
  if (!run) return <Skeleton className="h-[70vh] w-full" />;

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <RunHeader run={run} />
        {siblings.length > 0 && (
          <div className="flex items-center gap-1.5">
            <Select
              items={siblings.map((s) => ({
                value: s.id,
                label: `${when(s.started_at)} · ${shortModel(s.model)}`,
              }))}
              value={other}
              onValueChange={(v) => v && setOther(String(v))}
            >
              <SelectTrigger size="sm" aria-label="Run to compare with">
                <SelectValue placeholder="Another run of this case" />
              </SelectTrigger>
              <SelectContent>
                {siblings.map((s) => (
                  <SelectItem key={s.id} value={s.id}>
                    {when(s.started_at)} · {shortModel(s.model)} · {s.status}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Button
              size="sm"
              variant="outline"
              disabled={!other}
              onClick={() => router.push(`/runs/compare?a=${runId}&b=${other}`)}
            >
              <GitCompareIcon />
              Compare
            </Button>
          </div>
        )}
      </div>

      <section className="space-y-2 rounded-xl border bg-background p-3">
        <h2 className="text-sm font-semibold">Prompt</h2>
        {ctx && (
          <>
            {ctx.prompt_matches ? (
              <details>
                <summary className="cursor-pointer text-xs text-muted-foreground">
                  System prompt (same as today, hash {ctx.prompt_hash})
                </summary>
                <pre className="mt-1 max-h-96 overflow-auto rounded-md bg-muted p-2 text-[11px] whitespace-pre-wrap">
                  {ctx.system_prompt}
                </pre>
              </details>
            ) : (
              <p className="text-xs text-muted-foreground">
                The system prompt has changed since this run (hash {ctx.prompt_hash}); runs store
                only the hash, so its text isn&apos;t shown.
              </p>
            )}
            <p className="text-xs">
              <span className="text-muted-foreground">Task: </span>
              {ctx.task_prompt}
            </p>
          </>
        )}
      </section>

      <section className="space-y-2">
        <h2 className="text-sm font-semibold">Steps</h2>
        <TraceSteps run={run} />
      </section>

      {run.findings && (
        <section className="space-y-2">
          <h2 className="text-sm font-semibold">Findings</h2>
          <pre className="overflow-auto rounded-xl border bg-background p-3 text-[11px] leading-4 whitespace-pre-wrap">
            {JSON.stringify(run.findings, null, 2)}
          </pre>
        </section>
      )}
      {run.letter && (
        <section className="space-y-2">
          <h2 className="text-sm font-semibold">Appeal letter</h2>
          <div className="rounded-xl border bg-background p-4">
            <Markdown text={run.letter} />
          </div>
        </section>
      )}
    </div>
  );
}
