import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { getCausedEvents, getEvent } from "@/lib/api";
import { isRegistryId } from "@/lib/registry";
import {
  causedEventsErrorText,
  displayPayload,
  emptyCausedEventsText,
  emptyPayloadText,
  formatActor,
  formatEventTimestamp,
  formatSubject,
  missingCauseText,
} from "@/lib/events";

type EventPageProps = {
  params: Promise<{ eventId: string }>;
};

export const metadata: Metadata = {
  title: "Research event",
};

export default async function EventDetailPage({ params }: EventPageProps) {
  const { eventId } = await params;
  if (!isRegistryId(eventId)) {
    notFound();
  }

  const loaded = await getEvent(eventId);
  if (!loaded.ok) {
    if (loaded.status === 404) {
      notFound();
    }
    return (
      <div className="mx-auto w-full max-w-6xl border border-line bg-surface px-5 py-5">
        <p className="text-sm leading-6 text-muted">The observatory could not load this event.</p>
      </div>
    );
  }

  const event = loaded.record;
  const caused = await getCausedEvents(eventId);
  const occurred = formatEventTimestamp(event.occurred_at);
  const recorded = formatEventTimestamp(event.recorded_at);
  const payloadText = displayPayload(event.payload);
  const payloadIsEmpty = payloadText === emptyPayloadText;

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-3xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Research event
        </p>
        <h1 className="mt-2 break-all font-mono text-2xl font-medium tracking-tight text-foreground">
          {event.event_type}
        </h1>
        <p className="mt-3 text-sm leading-6 text-quiet">
          Schema version {event.schema_version}. This record is append-only.
        </p>
      </header>

      <div className="grid gap-px border border-line bg-line sm:grid-cols-2">
        <div className="bg-surface px-5 py-5">
          <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">Occurred</p>
          <p className="mt-2 text-sm text-foreground">{occurred ?? event.occurred_at}</p>
          <p className="mt-2 text-sm leading-6 text-quiet">Claimed time of the event.</p>
        </div>
        <div className="bg-surface px-5 py-5">
          <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">Recorded</p>
          <p className="mt-2 text-sm text-foreground">{recorded ?? event.recorded_at}</p>
          <p className="mt-2 text-sm leading-6 text-quiet">Time the database stored the event.</p>
        </div>
      </div>

      <div className="max-w-3xl border border-line bg-surface px-5 py-5">
        <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">Actor</p>
        <p className="mt-2 break-all text-sm text-foreground">
          {formatActor(event.actor_type, event.actor_id)}
        </p>
        <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">Subject</p>
        <p className="mt-2 break-all text-sm text-foreground">
          {formatSubject(event.subject_type, event.subject_id)}
        </p>
        <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
          Correlation
        </p>
        <p className="mt-2 break-all text-sm text-foreground">
          {event.correlation_id ?? "Not recorded."}
        </p>
        <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
          Causation
        </p>
        {event.causation_id ? (
          <p className="mt-2 break-all text-sm">
            <Link href={`/events/${event.causation_id}`} className="hover:text-accent">
              {event.causation_id}
            </Link>
          </p>
        ) : (
          <p className="mt-2 text-sm text-quiet">{missingCauseText}</p>
        )}
      </div>

      <section className="max-w-3xl border border-line bg-surface px-5 py-5">
        <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">Payload</h2>
        {payloadIsEmpty ? (
          <p className="mt-3 text-sm leading-6 text-muted">{emptyPayloadText}</p>
        ) : (
          <pre className="mt-3 overflow-x-auto whitespace-pre-wrap break-all font-mono text-xs leading-5 text-muted">
            {payloadText}
          </pre>
        )}
      </section>

      <section className="max-w-3xl">
        <h2 className="text-lg font-medium tracking-tight text-foreground">Caused events</h2>
        {!caused.ok ? (
          <p className="mt-3 text-sm leading-6 text-muted">{causedEventsErrorText}</p>
        ) : null}
        {caused.ok && caused.items.length === 0 ? (
          <p className="mt-3 text-sm leading-6 text-muted">{emptyCausedEventsText}</p>
        ) : null}
        {caused.ok && caused.items.length > 0 ? (
          <ul className="mt-3 flex flex-col gap-3">
            {caused.items.map((item) => (
              <li key={item.id} className="border border-line bg-surface px-4 py-4">
                <Link
                  href={`/events/${item.id}`}
                  className="break-all font-mono text-sm hover:text-accent"
                >
                  {item.event_type}
                </Link>
                <p className="mt-2 text-sm text-quiet">
                  Occurred {formatEventTimestamp(item.occurred_at) ?? item.occurred_at}
                </p>
              </li>
            ))}
          </ul>
        ) : null}
        {caused.ok && caused.items.length === 100 ? (
          <p className="mt-3 text-sm text-quiet">This list stops at 100 events.</p>
        ) : null}
      </section>

      <p>
        <Link href="/events" className="text-sm text-accent">
          Back to events
        </Link>
      </p>
    </div>
  );
}
