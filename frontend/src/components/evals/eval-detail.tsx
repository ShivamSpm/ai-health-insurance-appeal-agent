"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { api, type EvalDetail as Detail, type EvalFailures, type MetricStat } from "@/lib/api";
import { cn } from "@/lib/utils";
import { metricValue, money, scoreColor, shortModel, when } from "@/lib/format";

function MetricsTable({
  metrics,
  selected,
  onSelect,
  interactive = true,
}: {
  metrics: MetricStat[];
  selected: string | null;
  onSelect: (name: string) => void;
  interactive?: boolean;
}) {
  return (
    <div className="overflow-hidden rounded-xl border bg-background">
      <table className="w-full text-sm">
        <thead className="border-b bg-muted/50 text-left text-xs text-muted-foreground">
          <tr>
            <th className="px-3 py-2 font-medium">Metric</th>
            <th className="px-3 py-2 text-right font-medium">Score</th>
            <th className="px-3 py-2 text-right font-medium">Cases</th>
            <th className="hidden px-3 py-2 font-medium md:table-cell">What it measures</th>
          </tr>
        </thead>
        <tbody>
          {metrics.map((m) => {
            const clickable =
              interactive && m.higher_is_better !== null && m.name !== "ambiguity_precision";
            return (
              <tr
                key={m.name}
                onClick={() => clickable && onSelect(m.name)}
                className={cn(
                  "border-b last:border-0",
                  clickable && "cursor-pointer hover:bg-muted/40",
                  selected === m.name && "bg-muted",
                )}
              >
                <td className="px-3 py-1.5 font-mono text-xs">{m.name}</td>
                <td className="px-3 py-1.5 text-right">
                  <span
                    className={cn(
                      "rounded px-1.5 py-0.5 tabular-nums",
                      m.is_rate && scoreColor(m.mean, m.higher_is_better),
                    )}
                  >
                    {metricValue(m.mean, m)}
                  </span>
                  {m.sd > 0 && (
                    <span className="ml-1 text-xs text-muted-foreground tabular-nums">
                      ± {m.is_rate ? Math.round(m.sd * 100) : m.sd.toFixed(2)}
                    </span>
                  )}
                </td>
                <td className="px-3 py-1.5 text-right text-muted-foreground tabular-nums">
                  {m.n_cases ?? ""}
                </td>
                <td className="hidden px-3 py-1.5 text-xs text-muted-foreground md:table-cell">
                  {m.description}
                  {m.higher_is_better === false && " (lower is better)"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function CaseGrid({
  detail,
  onPick,
}: {
  detail: Detail;
  onPick: (metric: string, caseId: string) => void;
}) {
  // ambiguity_precision is derived per pass, so it has no per-case values.
  const cols = detail.metrics.filter(
    (m) => m.is_rate && m.higher_is_better !== null && m.name !== "ambiguity_precision",
  );
  return (
    <div className="overflow-x-auto rounded-xl border bg-background">
      <table className="text-xs">
        <thead>
          <tr className="border-b">
            <th className="sticky left-0 bg-background px-2 py-1 text-left font-medium">Case</th>
            {cols.map((m) => (
              <th key={m.name} className="h-36 px-0.5 align-bottom font-normal">
                <div className="mx-auto w-4 [writing-mode:vertical-rl] rotate-180 whitespace-nowrap">
                  {m.name}
                </div>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {detail.cases.map((c) => (
            <tr key={c.case_id} className="border-b last:border-0">
              <td className="sticky left-0 bg-background px-2 py-0.5 whitespace-nowrap">
                <span className="font-mono">{c.case_id}</span>{" "}
                {c.hard_kind && (
                  <Badge variant="outline" className="ml-1 h-4 px-1 text-[10px]">
                    {c.hard_kind.replace("_", " ")}
                  </Badge>
                )}
              </td>
              {cols.map((m) => {
                const v = c.scores[m.name];
                return (
                  <td key={m.name} className="p-0.5">
                    <button
                      type="button"
                      disabled={v == null}
                      onClick={() => onPick(m.name, c.case_id)}
                      title={`${c.case_id} · ${m.name}: ${metricValue(v, m)}`}
                      className={cn(
                        "block h-5 w-7 rounded-sm text-[10px] tabular-nums",
                        scoreColor(v, m.higher_is_better),
                      )}
                    >
                      {v == null ? "" : Math.round(v * 100)}
                    </button>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function show(value: unknown): string {
  if (typeof value === "string") return value;
  if (Array.isArray(value) && value.every((v) => typeof v === "string")) return value.join(", ");
  return JSON.stringify(value);
}

function FailureBrowser({
  evalId,
  metric,
  caseId,
  onClearCase,
}: {
  evalId: string;
  metric: string;
  caseId: string | null;
  onClearCase: () => void;
}) {
  const [data, setData] = useState<EvalFailures | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api.evalFailures(evalId, metric).then(
      (d) => !cancelled && setData(d),
      (e: Error) => !cancelled && setError(e.message),
    );
    return () => {
      cancelled = true;
    };
  }, [evalId, metric]);

  if (error) return <p className="text-sm text-destructive">{error}</p>;
  if (!data || data.metric !== metric) return <Skeleton className="h-40 w-full" />;
  const rows = caseId ? data.rows.filter((r) => r.case_id === caseId) : data.rows;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-baseline gap-2">
        <h2 className="font-mono text-sm font-semibold">{metric}</h2>
        <span className="text-xs text-muted-foreground">{data.description}</span>
        <span className="text-xs">
          {rows.length} failing run{rows.length === 1 ? "" : "s"}
          {caseId && (
            <>
              {" "}
              in {caseId} ·{" "}
              <button type="button" className="underline" onClick={onClearCase}>
                show all cases
              </button>
            </>
          )}
        </span>
      </div>
      {!caseId && data.rows.length > 0 && (
        <pre className="max-h-64 overflow-auto rounded-lg bg-muted p-3 text-[11px] leading-4">
          {data.tally}
        </pre>
      )}
      <div className="space-y-2">
        {rows.map((r) => (
          <div
            key={`${r.case_id}-${r.pass_no}`}
            className="rounded-lg border bg-background p-3 text-xs"
          >
            <div className="mb-1 flex flex-wrap items-center gap-2">
              <span className="font-mono font-medium">{r.case_id}</span>
              <span className="text-muted-foreground">pass {r.pass_no}</span>
              <span className="text-muted-foreground">
                score {r.value == null ? "n/a" : Math.round(r.value * 100) + "%"}
              </span>
              <Link href={`/runs/${r.run_id}`} className="ml-auto text-blue-700 hover:underline">
                Open trace
              </Link>
            </div>
            <div className="grid gap-1 md:grid-cols-[5rem_1fr]">
              <span className="text-muted-foreground">Expected</span>
              <pre className="break-words whitespace-pre-wrap">{show(r.expected)}</pre>
              <span className="text-muted-foreground">Actual</span>
              <pre className="break-words whitespace-pre-wrap">{show(r.actual)}</pre>
            </div>
          </div>
        ))}
        {rows.length === 0 && <p className="text-sm text-muted-foreground">No failures.</p>}
      </div>
    </div>
  );
}

export function EvalDetail({ evalId }: { evalId: string }) {
  const [detail, setDetail] = useState<Detail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [metric, setMetric] = useState<string | null>(null);
  const [caseId, setCaseId] = useState<string | null>(null);

  useEffect(() => {
    api.eval(evalId).then(setDetail, (e: Error) => setError(e.message));
  }, [evalId]);

  const firstFailing = useMemo(
    () =>
      detail?.metrics.find(
        (m) =>
          m.is_rate &&
          m.mean != null &&
          m.higher_is_better !== null &&
          m.name !== "ambiguity_precision" &&
          (m.higher_is_better ? m.mean < 1 : m.mean > 0),
      )?.name ?? null,
    [detail],
  );
  const selected = metric ?? firstFailing;

  if (error) return <p className="text-sm text-destructive">{error}</p>;
  if (!detail) return <Skeleton className="h-[70vh] w-full" />;

  return (
    <div className="space-y-4">
      <div>
        <div className="flex flex-wrap items-baseline gap-x-3">
          <h1 className="text-xl font-semibold tracking-tight">{detail.name}</h1>
          <span className="font-mono text-xs text-muted-foreground">{detail.id}</span>
        </div>
        <p className="text-sm text-muted-foreground">
          {shortModel(detail.model)} · {detail.n_cases} cases × {detail.repeats} passes ·{" "}
          {money(detail.total_cost_usd, 2)} · run {when(detail.created_at)} · scored{" "}
          {when(detail.scored_at)}
        </p>
        <p className="font-mono text-[11px] text-muted-foreground">
          git {detail.git_sha} · prompt {detail.prompt_hash} · labels {detail.labels_hash}
        </p>
      </div>

      {detail.heldout ? (
        <div className="max-w-3xl space-y-2">
          <p className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900">
            Held-out set: only metrics are shown. Per-case scores, failures and traces stay hidden
            so these cases can&apos;t shape later fixes. Failure counts per metric are in the
            Markdown report.
          </p>
          <MetricsTable
            metrics={detail.metrics}
            selected={null}
            onSelect={() => {}}
            interactive={false}
          />
        </div>
      ) : (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
          <div className="space-y-4">
            <MetricsTable
              metrics={detail.metrics}
              selected={selected}
              onSelect={(name) => {
                setMetric(name);
                setCaseId(null);
              }}
            />
            <div>
              <h2 className="mb-2 text-sm font-semibold">Cases × metrics</h2>
              <p className="mb-2 text-xs text-muted-foreground">
                Mean across passes. Click a cell to see that case&apos;s failing runs.
              </p>
              <CaseGrid
                detail={detail}
                onPick={(m, c) => {
                  setMetric(m);
                  setCaseId(c);
                }}
              />
            </div>
          </div>
          <div className="xl:sticky xl:top-4 xl:max-h-[calc(100vh-2rem)] xl:self-start xl:overflow-y-auto">
            <div className="rounded-xl border bg-background p-4">
              {selected ? (
                <FailureBrowser
                  key={selected}
                  evalId={detail.id}
                  metric={selected}
                  caseId={caseId}
                  onClearCase={() => setCaseId(null)}
                />
              ) : (
                <p className="text-sm text-muted-foreground">Every metric is perfect.</p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
