import Link from "next/link";

import { Ruled, RuledCell } from "@/components/ui/Ruled";
import { getRuns } from "@/lib/api";
import { formatEventTimestamp } from "@/lib/events";
import {
  RUN_PAGE_SIZE,
  emptyRunsText,
  parseEventPage,
  runLoadErrorText,
  runStatusLabel,
  runStatusTone,
  runWorkflowNote,
} from "@/lib/runs";

export async function RunRegister({ pageParam }: { pageParam?: string }) {
  const page = parseEventPage(pageParam);
  const offset = (page - 1) * RUN_PAGE_SIZE;
  const result = await getRuns(RUN_PAGE_SIZE + 1, offset);
  const items = result.ok ? result.items.slice(0, RUN_PAGE_SIZE) : [];
  const hasNext = result.ok && result.items.length > RUN_PAGE_SIZE;

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-2xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Observatory
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">
          Research runs
        </h1>
        <p className="mt-3 text-sm leading-6 text-muted">{runWorkflowNote}</p>
      </header>
      {!result.ok ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">{runLoadErrorText}</p>
        </div>
      ) : null}
      {result.ok && page === 1 && result.items.length === 0 ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">{emptyRunsText}</p>
        </div>
      ) : null}
      {result.ok && result.items.length === 0 && page > 1 ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">
            No research runs are recorded on this page.
          </p>
          <Link href="/runs" className="mt-3 inline-block text-sm text-accent">
            Back to the first page
          </Link>
        </div>
      ) : null}
      {items.length > 0 ? (
        <Ruled>
          {items.map((run) => {
            const tone = runStatusTone(run.status);
            return (
              <RuledCell key={run.id}>
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0 max-w-2xl">
                    <h2 className="text-lg font-medium tracking-tight text-foreground">
                      <Link href={`/runs/${run.id}`} className="hover:text-accent">
                        {run.title}
                      </Link>
                    </h2>
                    <p className="mt-2 text-sm text-quiet">
                      <Link href={`/questions/${run.question_id}`} className="hover:text-accent">
                        {run.question.title}
                      </Link>
                    </p>
                    <p className="mt-2 text-sm text-muted">
                      Created {formatEventTimestamp(run.created_at) ?? run.created_at}
                    </p>
                    <p className="mt-1 text-sm text-quiet">
                      Updated {formatEventTimestamp(run.updated_at) ?? run.updated_at}
                    </p>
                  </div>
                  <p
                    className={`font-mono text-[11px] uppercase tracking-[0.14em] ${
                      tone === "caution"
                        ? "text-caution"
                        : tone === "accent"
                          ? "text-accent"
                          : "text-quiet"
                    }`}
                  >
                    {runStatusLabel(run.status)}
                  </p>
                </div>
              </RuledCell>
            );
          })}
        </Ruled>
      ) : null}
      {result.ok && (page > 1 || hasNext) ? (
        <nav className="flex flex-wrap items-center gap-4 text-sm" aria-label="Run pages">
          {page > 1 ? (
            <Link href={page === 2 ? "/runs" : `/runs?page=${page - 1}`} className="text-accent">
              Previous page
            </Link>
          ) : null}
          <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
            Page {page}
          </p>
          {hasNext ? (
            <Link href={`/runs?page=${page + 1}`} className="text-accent">
              Next page
            </Link>
          ) : null}
        </nav>
      ) : null}
    </div>
  );
}
