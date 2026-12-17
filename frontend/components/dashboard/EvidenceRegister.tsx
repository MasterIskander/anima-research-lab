import Link from "next/link";

import { Ruled, RuledCell } from "@/components/ui/Ruled";
import { getEvidenceRecords } from "@/lib/api";
import { evidenceTypeLabel } from "@/lib/registry";

const emptyExplanation =
  "Registered evidence is not automatically reliable. Provenance stays with the record, and the same record may support one claim while challenging another.";

export async function EvidenceRegister() {
  const result = await getEvidenceRecords();

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-2xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Observatory
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">Evidence</h1>
      </header>
      {!result.ok ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">
            The observatory could not load evidence.
          </p>
        </div>
      ) : null}
      {result.ok && result.items.length === 0 ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">No evidence registered yet.</p>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-quiet">{emptyExplanation}</p>
        </div>
      ) : null}
      {result.ok && result.items.length > 0 ? (
        <Ruled>
          {result.items.map((record) => (
            <RuledCell key={record.id}>
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="max-w-2xl">
                  <h2 className="text-lg font-medium tracking-tight text-foreground">
                    <Link href={`/evidence/${record.id}`} className="hover:text-accent">
                      {record.title}
                    </Link>
                  </h2>
                  <p className="mt-2 text-sm leading-6 text-muted">{record.description}</p>
                </div>
                <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
                  {evidenceTypeLabel(record.evidence_type)}
                </p>
              </div>
            </RuledCell>
          ))}
        </Ruled>
      ) : null}
    </div>
  );
}
