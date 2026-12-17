import Link from "next/link";

import { Ruled, RuledCell } from "@/components/ui/Ruled";
import { getClaims } from "@/lib/api";
import { statusLabel, statusTone } from "@/lib/registry";

const emptyExplanation =
  "A claim is an auditable proposition. It is not automatically a fact, and evidence links do not change its recorded status.";

export async function ClaimRegister() {
  const result = await getClaims();

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-2xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Observatory
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">Claims</h1>
      </header>
      {!result.ok ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">
            The observatory could not load claims.
          </p>
        </div>
      ) : null}
      {result.ok && result.items.length === 0 ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">No claims registered yet.</p>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-quiet">{emptyExplanation}</p>
        </div>
      ) : null}
      {result.ok && result.items.length > 0 ? (
        <Ruled>
          {result.items.map((claim) => {
            const tone = statusTone(claim.status);
            return (
              <RuledCell key={claim.id}>
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="max-w-2xl">
                    <h2 className="text-lg font-medium tracking-tight text-foreground">
                      <Link href={`/claims/${claim.id}`} className="hover:text-accent">
                        {claim.statement}
                      </Link>
                    </h2>
                    <p className="mt-2 text-sm text-quiet">Question: {claim.question.title}</p>
                    {claim.hypothesis ? (
                      <p className="mt-1 text-sm text-quiet">Hypothesis: {claim.hypothesis.title}</p>
                    ) : null}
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
                    {statusLabel(claim.status)}
                  </p>
                </div>
              </RuledCell>
            );
          })}
        </Ruled>
      ) : null}
    </div>
  );
}
