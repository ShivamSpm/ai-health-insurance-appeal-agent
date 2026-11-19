"use client";

import { CheckCircle2Icon, CircleIcon } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { Markdown } from "@/components/workspace/markdown";
import {
  api,
  type Calibration,
  type CalibrationItem,
  type CalibrationLabel,
  type CalibrationReport,
} from "@/lib/api";
import { CRITERION_LABEL } from "@/lib/format";
import { cn } from "@/lib/utils";

type CriterionName = keyof CalibrationLabel;
type Draft = Record<CriterionName, { pass: boolean | null; note: string }>;

function emptyDraft(item: CalibrationItem): Draft {
  const l = item.label;
  return {
    grounded: { pass: l?.grounded.pass ?? null, note: l?.grounded.note ?? "" },
    addresses_reason: { pass: l?.addresses_reason.pass ?? null, note: l?.addresses_reason.note ?? "" },
    no_invented_facts: { pass: l?.no_invented_facts.pass ?? null, note: l?.no_invented_facts.note ?? "" },
  };
}

function LabelForm({
  item,
  criteria,
  onSaved,
}: {
  item: CalibrationItem;
  criteria: Calibration["criteria"];
  onSaved: (label: CalibrationLabel) => void;
}) {
  const [draft, setDraft] = useState<Draft>(() => emptyDraft(item));
  const [saving, setSaving] = useState(false);
  const complete = Object.values(draft).every((c) => c.pass !== null);

  async function save() {
    const label = Object.fromEntries(
      Object.entries(draft).map(([k, v]) => [k, { pass: v.pass as boolean, note: v.note.trim() }]),
    ) as CalibrationLabel;
    setSaving(true);
    try {
      onSaved(await api.saveLabel(item.run_id, label));
      toast.success(`Saved labels for ${item.case_id}.`);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      {criteria.map((c) => {
        const name = c.name as CriterionName;
        const v = draft[name];
        return (
          <fieldset key={c.name} className="space-y-1.5">
            <legend className="text-sm font-semibold">{CRITERION_LABEL[c.name] ?? c.name}</legend>
            <p className="text-xs text-muted-foreground">{c.description}</p>
            <div className="flex gap-1.5" role="radiogroup" aria-label={CRITERION_LABEL[c.name]}>
              {([true, false] as const).map((p) => (
                <Button
                  key={String(p)}
                  size="sm"
                  role="radio"
                  aria-checked={v.pass === p}
                  variant={v.pass === p ? (p ? "default" : "destructive") : "outline"}
                  onClick={() => setDraft((d) => ({ ...d, [name]: { ...d[name], pass: p } }))}
                >
                  {p ? "Pass" : "Fail"}
                </Button>
              ))}
            </div>
            <Textarea
              aria-label={`Note on ${CRITERION_LABEL[c.name]}`}
              placeholder="Why? Quote the sentence if it fails."
              value={v.note}
              onChange={(e) => setDraft((d) => ({ ...d, [name]: { ...d[name], note: e.target.value } }))}
              className="min-h-12 text-xs"
            />
          </fieldset>
        );
      })}
      <Button onClick={save} disabled={!complete || saving}>
        {saving ? "Saving..." : item.label ? "Update labels" : "Save labels"}
      </Button>
    </div>
  );
}

function pct(v: number | null | undefined) {
  return v == null ? "n/a" : `${Math.round(v * 100)}%`;
}

function Report({ report }: { report: CalibrationReport }) {
  if (report.judged < report.sample_size) {
    return (
      <p className="text-sm">
        All letters are labeled. The judge has scored {report.judged} of {report.sample_size}. Run{" "}
        <code className="rounded bg-muted px-1">uv run appeal-agent calibrate judge</code> (about
        $0.45), then reload.
      </p>
    );
  }
  return (
    <div className="space-y-4">
      <p className="text-xs text-muted-foreground">
        Judge <span className="font-mono">{report.judge_model}</span> · rubric{" "}
        <span className="font-mono">{report.rubric_hash}</span> · a criterion is trusted at{" "}
        {pct(report.agreement_bar)} agreement. Kappa is agreement beyond chance (n/a when both raters
        gave every letter the same answer).
      </p>
      <div className="overflow-hidden rounded-xl border bg-background">
        <table className="w-full text-sm">
          <thead className="border-b bg-muted/50 text-left text-xs text-muted-foreground">
            <tr>
              <th className="px-3 py-2 font-medium">Criterion</th>
              <th className="px-3 py-2 text-right font-medium">Agreement</th>
              <th className="px-3 py-2 text-right font-medium">Kappa</th>
              <th className="px-3 py-2 text-right font-medium">You pass</th>
              <th className="px-3 py-2 text-right font-medium">Judge passes</th>
              <th className="px-3 py-2 font-medium">Trusted</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(report.criteria).map(([name, c]) => (
              <tr key={name} className="border-b last:border-0">
                <td className="px-3 py-1.5">{CRITERION_LABEL[name] ?? name}</td>
                <td className="px-3 py-1.5 text-right tabular-nums">{pct(c.agreement)}</td>
                <td className="px-3 py-1.5 text-right tabular-nums">
                  {c.kappa == null ? "n/a" : c.kappa.toFixed(2)}
                </td>
                <td className="px-3 py-1.5 text-right tabular-nums">{pct(c.human_pass_rate)}</td>
                <td className="px-3 py-1.5 text-right tabular-nums">{pct(c.judge_pass_rate)}</td>
                <td
                  className={cn(
                    "px-3 py-1.5 font-medium",
                    c.trusted ? "text-emerald-700" : "text-red-700",
                  )}
                >
                  {c.trusted ? "Yes" : "No: revise the rubric"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {Object.entries(report.criteria).map(([name, c]) =>
        c.disagreements.length === 0 ? null : (
          <div key={name} className="space-y-2">
            <h3 className="text-sm font-semibold">Disagreements: {CRITERION_LABEL[name] ?? name}</h3>
            {c.disagreements.map((d) => (
              <div key={d.run_id} className="rounded-lg border bg-background p-3 text-xs">
                <div className="mb-1 font-mono font-medium">{d.case_id}</div>
                <p>
                  <span className="font-medium">You: {d.human ? "pass" : "fail"}.</span>{" "}
                  {d.human_note || "(no note)"}
                </p>
                <p>
                  <span className="font-medium">Judge: {d.judge ? "pass" : "fail"}.</span>{" "}
                  {d.judge_reason}
                </p>
              </div>
            ))}
          </div>
        ),
      )}
    </div>
  );
}

export function CalibrationPage() {
  const [data, setData] = useState<Calibration | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [index, setIndex] = useState(0);
  const [tab, setTab] = useState("letter");
  const [report, setReport] = useState<CalibrationReport | null>(null);

  const allLabeled = data !== null && data.items.length > 0 && data.labeled === data.items.length;

  const loadReport = useCallback(() => {
    api.calibrationReport().then(setReport, () => setReport(null));
  }, []);

  useEffect(() => {
    api.calibration().then(
      (d) => {
        setData(d);
        const firstOpen = d.items.findIndex((i) => !i.label);
        setIndex(firstOpen === -1 ? 0 : firstOpen);
      },
      (e: Error) => setError(e.message),
    );
  }, []);

  useEffect(() => {
    if (allLabeled) loadReport();
  }, [allLabeled, loadReport]);

  if (error) return <p className="text-sm text-destructive">{error}</p>;
  if (!data) return <Skeleton className="h-[70vh] w-full" />;
  if (data.items.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        No calibration sample yet. Run{" "}
        <code className="rounded bg-muted px-1">uv run appeal-agent calibrate sample --eval EVAL_ID</code>.
      </p>
    );
  }

  const item = data.items[index];

  function onSaved(label: CalibrationLabel) {
    setData((d) => {
      if (!d) return d;
      const items = d.items.map((it, i) => (i === index ? { ...it, label } : it));
      return { ...d, items, labeled: items.filter((i) => i.label).length };
    });
    const next = data!.items.findIndex((it, i) => i !== index && !it.label);
    if (next !== -1) {
      setIndex(next);
      setTab("letter");
    }
  }

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Judge calibration</h1>
        <p className="text-sm text-muted-foreground">
          Label each letter pass or fail on the three criteria. The judge&apos;s verdicts stay hidden
          until all {data.items.length} are labeled, so your labels aren&apos;t anchored on it.{" "}
          <span className="font-medium text-foreground">
            {data.labeled}/{data.items.length} labeled.
          </span>
        </p>
      </div>

      {allLabeled && (
        <section className="space-y-2 rounded-xl border bg-background p-4">
          <h2 className="text-sm font-semibold">Agreement with the judge</h2>
          {report ? <Report report={report} /> : <Skeleton className="h-24 w-full" />}
        </section>
      )}

      <div className="grid gap-4 lg:grid-cols-[13rem_minmax(0,1fr)_minmax(0,22rem)]">
        <ol className="space-y-1" aria-label="Letters to label">
          {data.items.map((it, i) => (
            <li key={it.run_id}>
              <button
                type="button"
                onClick={() => {
                  setIndex(i);
                  setTab("letter");
                }}
                className={cn(
                  "flex w-full items-center gap-2 rounded-md px-2 py-1 text-left text-xs hover:bg-muted",
                  i === index && "bg-muted font-medium",
                )}
              >
                {it.label ? (
                  <CheckCircle2Icon className="size-4 text-emerald-600" />
                ) : (
                  <CircleIcon className="size-4 text-muted-foreground" />
                )}
                <span className="font-mono">{it.case_id}</span>
              </button>
            </li>
          ))}
        </ol>

        <div className="min-w-0 space-y-2">
          <div className="text-sm">
            <span className="font-mono font-semibold">{item.case_id}</span>{" "}
            <span className="text-muted-foreground">
              {item.title} · {item.plan_name}
            </span>
          </div>
          <Tabs
            value={tab}
            onValueChange={(v) => setTab(String(v))}
            key={item.run_id}
          >
            <TabsList>
              <TabsTrigger value="letter">Appeal letter</TabsTrigger>
              <TabsTrigger value="denial">Denial letter</TabsTrigger>
              <TabsTrigger value="note">Member note</TabsTrigger>
              <TabsTrigger value="sections">Cited sections ({item.cited_sections.length})</TabsTrigger>
            </TabsList>
            <div className="max-h-[70vh] overflow-y-auto rounded-xl border bg-background p-4">
              <TabsContent value="letter">
                <Markdown
                  text={item.letter}
                  onCite={(id) => {
                    setTab("sections");
                    setTimeout(
                      () => document.getElementById(`cal-${id}`)?.scrollIntoView({ behavior: "smooth" }),
                      50,
                    );
                  }}
                />
              </TabsContent>
              <TabsContent value="denial">
                <Markdown text={item.denial_letter} />
              </TabsContent>
              <TabsContent value="note">
                <Markdown text={item.member_note || "_No note._"} />
              </TabsContent>
              <TabsContent value="sections" className="space-y-3">
                {item.cited_sections.map((s) => (
                  <div key={s.chunk_id} id={`cal-${s.chunk_id}`} className="scroll-mt-2">
                    <div className="text-sm font-semibold">
                      [{s.chunk_id}] {s.title}
                    </div>
                    <Markdown text={s.text} className="text-[13px]" />
                  </div>
                ))}
              </TabsContent>
            </div>
          </Tabs>
        </div>

        <div className="rounded-xl border bg-background p-4">
          <LabelForm key={item.run_id} item={item} criteria={data.criteria} onSaved={onSaved} />
        </div>
      </div>
    </div>
  );
}
