import { Suspense } from "react";

import { TraceView } from "@/components/trace/trace-view";
import { Skeleton } from "@/components/ui/skeleton";

async function Trace({ params }: { params: PageProps<"/runs/[runId]">["params"] }) {
  const { runId } = await params;
  return <TraceView runId={runId} />;
}

export default function RunPage({ params }: PageProps<"/runs/[runId]">) {
  return (
    <Suspense fallback={<Skeleton className="h-[70vh] w-full" />}>
      <Trace params={params} />
    </Suspense>
  );
}
