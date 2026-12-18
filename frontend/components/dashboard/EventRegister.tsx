import Link from "next/link";

import { Ruled, RuledCell } from "@/components/ui/Ruled";
import { getEvents } from "@/lib/api";
import {
  EVENT_PAGE_SIZE,
  emptyEventPageText,
  emptyLedgerText,
  eventLoadErrorText,
  formatActor,
  formatEventTimestamp,
  formatSubject,
  hasNextEventPage,
  parseEventPage,
  visibleEvents,
} from "@/lib/events";

export async function EventRegister({ pageParam }: { pageParam?: string }) {
  const page = parseEventPage(pageParam);
  const offset = (page - 1) * EVENT_PAGE_SIZE;
  const result = await getEvents(EVENT_PAGE_SIZE + 1, offset);
  const items = result.ok ? visibleEvents(result.items, EVENT_PAGE_SIZE) : [];
  const hasNext = result.ok && hasNextEventPage(result.items.length, EVENT_PAGE_SIZE);

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-2xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Observatory
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">
          Research events
        </h1>
        <p className="mt-3 text-sm leading-6 text-muted">
          Occurred is the claimed time. Recorded is when the database stored the event.
          The ledger is append-only and was not backfilled.
        </p>
      </header>
      {!result.ok ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">{eventLoadErrorText}</p>
        </div>
      ) : null}
      {result.ok && page === 1 && result.items.length === 0 ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">{emptyLedgerText}</p>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-quiet">
            No historical activity was invented for programmes, projects, questions, hypotheses,
            claims, or evidence.
          </p>
        </div>
      ) : null}
      {result.ok && result.items.length === 0 && page > 1 ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">{emptyEventPageText}</p>
          <Link href="/events" className="mt-3 inline-block text-sm text-accent">
            Back to the first page
          </Link>
        </div>
      ) : null}
      {items.length > 0 ? (
        <Ruled>
          {items.map((event) => {
            const occurred = formatEventTimestamp(event.occurred_at);
            const recorded = formatEventTimestamp(event.recorded_at);
            return (
              <RuledCell key={event.id}>
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0 max-w-2xl">
                    <h2 className="break-all font-mono text-sm text-foreground">
                      <Link href={`/events/${event.id}`} className="hover:text-accent">
                        {event.event_type}
                      </Link>
                    </h2>
                    <p className="mt-2 text-sm text-muted">
                      Occurred {occurred ?? event.occurred_at}
                    </p>
                    <p className="mt-1 text-sm text-quiet">
                      Recorded {recorded ?? event.recorded_at}
                    </p>
                    <p className="mt-2 text-sm text-foreground">
                      {formatActor(event.actor_type, event.actor_id)}
                    </p>
                    <p className="mt-1 break-all text-sm text-quiet">
                      {formatSubject(event.subject_type, event.subject_id)}
                    </p>
                    {event.causation_id ? (
                      <p className="mt-2 break-all text-sm text-quiet">
                        Caused by{" "}
                        <Link href={`/events/${event.causation_id}`} className="hover:text-accent">
                          {event.causation_id}
                        </Link>
                      </p>
                    ) : null}
                  </div>
                  <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
                    Schema {event.schema_version}
                  </p>
                </div>
              </RuledCell>
            );
          })}
        </Ruled>
      ) : null}
      {result.ok && (page > 1 || hasNext) ? (
        <nav className="flex flex-wrap items-center gap-4 text-sm" aria-label="Event pages">
          {page > 1 ? (
            <Link
              href={page === 2 ? "/events" : `/events?page=${page - 1}`}
              className="text-accent"
            >
              Previous page
            </Link>
          ) : null}
          <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
            Page {page}
          </p>
          {hasNext ? (
            <Link href={`/events?page=${page + 1}`} className="text-accent">
              Next page
            </Link>
          ) : null}
        </nav>
      ) : null}
    </div>
  );
}
