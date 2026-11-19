import { Suspense } from "react";

import { EvalCompare } from "@/components/evals/eval-compare";
import { Skeleton } from "@/components/ui/skeleton";

async function Compare({ searchParams }: { searchParams: PageProps<"/evals/compare">["searchParams"] }) {
  const { a, b } = await searchParams;
  if (typeof a !== "string" || typeof b !== "string") {
    return <p className="text-sm text-muted-foreground">Pick two evals on the Evals page.</p>;
  }
  return <EvalCompare a={a} b={b} />;
}

export default function EvalComparePage({ searchParams }: PageProps<"/evals/compare">) {
  return (
    <Suspense fallback={<Skeleton className="h-[60vh] w-full" />}>
      <Compare searchParams={searchParams} />
    </Suspense>
  );
}
