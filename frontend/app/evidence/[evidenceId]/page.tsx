import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { getEvidenceClaims, getEvidenceRecord } from "@/lib/api";
import { evidenceTypeLabel, isRegistryId, relationLabel } from "@/lib/registry";

type EvidencePageProps = {
  params: Promise<{ evidenceId: string }>;
};

export const metadata: Metadata = {
  title: "Evidence",
};

export default async function EvidenceDetailPage({ params }: EvidencePageProps) {
  const { evidenceId } = await params;
  if (!isRegistryId(evidenceId)) {
    notFound();
  }

  const evidence = await getEvidenceRecord(evidenceId);
  if (!evidence.ok) {
    if (evidence.status === 404) {
      notFound();
    }
    return (
      <div className="mx-auto w-full max-w-6xl border border-line bg-surface px-5 py-5">
        <p className="text-sm leading-6 text-muted">
          The observatory could not load this evidence record.
        </p>
      </div>
    );
  }

  const links = await getEvidenceClaims(evidenceId);
  const record = evidence.record;
  const provenance = Object.entries({
    "Source identity": record.provenance.source_identity,
    "Source URL": record.provenance.source_url,
    "Source reference": record.provenance.source_reference,
    "Collection method": record.provenance.collection_method,
    "Collected at": record.provenance.collected_at,
    "Responsible actor": record.provenance.responsible_actor,
    Version: record.provenance.version,
    Checksum: record.provenance.checksum,
  }).filter((entry): entry is [string, string] => Boolean(entry[1]));

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-3xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">Evidence</p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">{record.title}</h1>
        <p className="mt-3 text-sm leading-6 text-muted">{record.description}</p>
        <p className="mt-4 font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
          {evidenceTypeLabel(record.evidence_type)}
        </p>
      </header>
      <section className="max-w-3xl border border-line bg-surface px-5 py-5">
        <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">Provenance</h2>
        {provenance.length === 0 && !record.source_url && !record.source_reference ? (
          <p className="mt-2 text-sm leading-6 text-muted">No provenance has been recorded.</p>
        ) : (
          <dl className="mt-3 flex flex-col gap-3">
            {record.source_reference ? (
              <div>
                <dt className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
                  Reference
                </dt>
                <dd className="mt-1 text-sm text-foreground">{record.source_reference}</dd>
              </div>
            ) : null}
            {record.source_url ? (
              <div>
                <dt className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
                  URL
                </dt>
                <dd className="mt-1 text-sm text-foreground">{record.source_url}</dd>
              </div>
            ) : null}
            {provenance.map(([label, value]) => (
              <div key={label}>
                <dt className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
                  {label}
                </dt>
                <dd className="mt-1 text-sm text-foreground">{value}</dd>
              </div>
            ))}
          </dl>
        )}
        {record.methodology ? (
          <>
            <h2 className="mt-4 font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
              Methodology
            </h2>
            <p className="mt-2 text-sm leading-6 text-muted">{record.methodology}</p>
          </>
        ) : null}
      </section>
      <section className="max-w-3xl">
        <h2 className="mb-3 font-mono text-[11px] uppercase tracking-[0.16em] text-quiet">
          Linked claims
        </h2>
        {!links.ok ? (
          <div className="border border-line bg-surface px-5 py-5">
            <p className="text-sm leading-6 text-muted">
              The observatory could not load claims for this evidence.
            </p>
          </div>
        ) : null}
        {links.ok && links.items.length === 0 ? (
          <div className="border border-line bg-surface px-5 py-5">
            <p className="text-sm leading-6 text-muted">No claims registered yet.</p>
          </div>
        ) : null}
        {links.ok && links.items.length > 0 ? (
          <ul className="flex flex-col gap-3">
            {links.items.map((link) => (
              <li key={link.id} className="border border-line bg-surface px-5 py-4">
                <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
                  {relationLabel(link.relation)}
                </p>
                <Link
                  href={`/claims/${link.claim.id}`}
                  className="mt-2 block text-sm text-foreground hover:text-accent"
                >
                  {link.claim.statement}
                </Link>
                {link.rationale ? (
                  <p className="mt-2 text-sm leading-6 text-muted">{link.rationale}</p>
                ) : null}
              </li>
            ))}
          </ul>
        ) : null}
      </section>
      <Link href="/evidence" className="text-sm text-accent">
        All evidence
      </Link>
    </div>
  );
}
