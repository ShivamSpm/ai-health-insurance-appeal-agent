"use client";

import { BrainIcon, WrenchIcon } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { RunDetail, Step } from "@/lib/api";
import { money, seconds, tokens } from "@/lib/format";
import { cn } from "@/lib/utils";

function pretty(json: string | null): string {
  if (!json) return "";
  try {
    const parsed = JSON.parse(json);
    if (parsed && typeof parsed === "object" && Object.keys(parsed).length === 0) return "";
    return JSON.stringify(parsed, null, 2);
  } catch {
    return json;
  }
}

function Block({ label, text, open }: { label: string; text: string; open?: boolean }) {
  if (!text) return null;
  return (
    <details open={open} className="group">
      <summary className="cursor-pointer text-[11px] font-medium text-muted-foreground">
        {label} <span className="font-normal">({text.length.toLocaleString()} chars)</span>
      </summary>
      <pre className="mt-1 max-h-96 overflow-auto rounded-md bg-muted p-2 text-[11px] leading-4 whitespace-pre-wrap">
        {text}
      </pre>
    </details>
  );
}

function LlmStep({ step }: { step: Step }) {
  const out = JSON.parse(step.output ?? "{}") as {
    content?: string | null;
    finish_reason?: string | null;
    tool_calls?: { id: string; name: string; arguments: string }[];
  };
  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <BrainIcon className="size-4 text-violet-600" />
        <span className="font-medium">Model call</span>
        <span className="text-muted-foreground tabular-nums">
          {seconds(step.latency_ms)} · {tokens(step.prompt_tokens)} in ({tokens(step.cached_tokens)}{" "}
          cached) / {tokens(step.completion_tokens)} out · {money(step.cost_usd, 4)}
        </span>
        {out.finish_reason && out.finish_reason !== "tool_calls" && (
          <Badge variant="outline" className="h-4 text-[10px]">
            {out.finish_reason}
          </Badge>
        )}
      </div>
      <Block label="Reasoning" text={step.reasoning ?? ""} />
      <Block label="Message" text={out.content ?? ""} open />
      {out.tool_calls?.map((tc) => (
        <Block key={tc.id} label={`Calls ${tc.name}`} text={pretty(tc.arguments)} />
      ))}
    </div>
  );
}

function ToolStep({ step }: { step: Step }) {
  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <WrenchIcon className={cn("size-4", step.invalid ? "text-red-600" : "text-sky-700")} />
        <span className="font-mono font-medium">{step.name}</span>
        <span className="text-muted-foreground tabular-nums">{seconds(step.latency_ms)}</span>
        {step.invalid && (
          <Badge variant="destructive" className="h-4 text-[10px]">
            rejected
          </Badge>
        )}
      </div>
      <Block label="Arguments" text={pretty(step.input)} />
      <Block label="Result" text={step.output ?? ""} open={step.invalid} />
    </div>
  );
}

export function TraceSteps({ run }: { run: RunDetail }) {
  return (
    <ol className="space-y-2">
      {run.steps.map((s) => (
        <li key={s.idx} className="flex gap-3 rounded-lg border bg-background p-3">
          <span className="w-6 shrink-0 text-right font-mono text-xs text-muted-foreground">
            {s.idx}
          </span>
          <div className="min-w-0 flex-1">
            {s.kind === "llm" ? <LlmStep step={s} /> : <ToolStep step={s} />}
          </div>
        </li>
      ))}
    </ol>
  );
}
