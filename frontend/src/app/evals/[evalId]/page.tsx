import { Suspense } from "react";

import { EvalDetail } from "@/components/evals/eval-detail";
import { Skeleton } from "@/components/ui/skeleton";

async function Detail({ params }: { params: PageProps<"/evals/[evalId]">["params"] }) {
  const { evalId } = await params;
  return <EvalDetail evalId={evalId} />;
}

export default function EvalPage({ params }: PageProps<"/evals/[evalId]">) {
  return (
    <Suspense fallback={<Skeleton className="h-[70vh] w-full" />}>
      <Detail params={params} />
    </Suspense>
  );
}
