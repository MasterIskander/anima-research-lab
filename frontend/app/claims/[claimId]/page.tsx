import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { getClaim, getClaimEvidence } from "@/lib/api";
import { isRegistryId, relationLabel, statusLabel, statusTone } from "@/lib/registry";

type ClaimPageProps = {
  params: Promise<{ claimId: string }>;
};

export const metadata: Metadata = {
  title: "Claim",
};

export default async function ClaimDetailPage({ params }: ClaimPageProps) {
  const { claimId } = await params;
  if (!isRegistryId(claimId)) {
    notFound();
  }

  const claim = await getClaim(claimId);
  if (!claim.ok) {
    if (claim.status === 404) {
      notFound();
    }
    return (
      <div className="mx-auto w-full max-w-6xl border border-line bg-surface px-5 py-5">
        <p className="text-sm leading-6 text-muted">The observatory could not load this claim.</p>
      </div>
    );
  }

  const links = await getClaimEvidence(claimId);
  const record = claim.record;
  const tone = statusTone(record.status);

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-3xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">Claim</p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">
          {record.statement}
        </h1>
        {record.explanation ? (
          <p className="mt-3 text-sm leading-6 text-muted">{record.explanation}</p>
        ) : null}
        <p
          className={`mt-4 font-mono text-[11px] uppercase tracking-[0.14em] ${
            tone === "caution" ? "text-caution" : tone === "accent" ? "text-accent" : "text-quiet"
          }`}
        >
          Recorded status: {statusLabel(record.status)}
        </p>
        <p className="mt-2 text-sm text-quiet">
          Evidence links do not change this status.
        </p>
      </header>
      <div className="max-w-3xl border border-line bg-surface px-5 py-5">
        <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
          Research question
        </p>
        <p className="mt-2 text-sm">
          <Link href={`/questions/${record.question_id}`} className="hover:text-accent">
            {record.question.title}
          </Link>
        </p>
        {record.hypothesis ? (
          <>
            <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
              Hypothesis
            </p>
            <p className="mt-2 text-sm">
              <Link href={`/hypotheses/${record.hypothesis.id}`} className="hover:text-accent">
                {record.hypothesis.title}
              </Link>
            </p>
          </>
        ) : null}
      </div>
      <section className="max-w-3xl">
        <h2 className="mb-3 font-mono text-[11px] uppercase tracking-[0.16em] text-quiet">
          Linked evidence
        </h2>
        {!links.ok ? (
          <div className="border border-line bg-surface px-5 py-5">
            <p className="text-sm leading-6 text-muted">
              The observatory could not load evidence for this claim.
            </p>
          </div>
        ) : null}
        {links.ok && links.items.length === 0 ? (
          <div className="border border-line bg-surface px-5 py-5">
            <p className="text-sm leading-6 text-muted">No evidence registered yet.</p>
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
                  href={`/evidence/${link.evidence.id}`}
                  className="mt-2 block text-sm text-foreground hover:text-accent"
                >
                  {link.evidence.title}
                </Link>
                {link.rationale ? (
                  <p className="mt-2 text-sm leading-6 text-muted">{link.rationale}</p>
                ) : null}
              </li>
            ))}
          </ul>
        ) : null}
      </section>
      <Link href="/claims" className="text-sm text-accent">
        All claims
      </Link>
    </div>
  );
}
