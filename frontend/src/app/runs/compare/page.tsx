import { Suspense } from "react";

import { RunCompare } from "@/components/trace/run-compare";
import { Skeleton } from "@/components/ui/skeleton";

async function Compare({ searchParams }: { searchParams: PageProps<"/runs/compare">["searchParams"] }) {
  const { a, b } = await searchParams;
  if (typeof a !== "string" || typeof b !== "string") {
    return <p className="text-sm text-muted-foreground">Open a trace and pick a run to compare.</p>;
  }
  return <RunCompare a={a} b={b} />;
}

export default function RunComparePage({ searchParams }: PageProps<"/runs/compare">) {
  return (
    <Suspense fallback={<Skeleton className="h-[70vh] w-full" />}>
      <Compare searchParams={searchParams} />
    </Suspense>
  );
}
