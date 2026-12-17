import Link from "next/link";

import { Ruled, RuledCell } from "@/components/ui/Ruled";
import { getHypotheses } from "@/lib/api";
import { statusLabel, statusTone } from "@/lib/registry";

const emptyExplanation =
  "Competing hypotheses will be registered as research progresses. Registration does not mean a hypothesis has been accepted.";

export async function HypothesisRegister() {
  const result = await getHypotheses();

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-2xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Observatory
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">Hypotheses</h1>
      </header>
      {!result.ok ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">
            The observatory could not load hypotheses.
          </p>
        </div>
      ) : null}
      {result.ok && result.items.length === 0 ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">No hypotheses registered yet.</p>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-quiet">{emptyExplanation}</p>
        </div>
      ) : null}
      {result.ok && result.items.length > 0 ? (
        <Ruled>
          {result.items.map((hypothesis) => {
            const tone = statusTone(hypothesis.status);
            return (
              <RuledCell key={hypothesis.id}>
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="max-w-2xl">
                    <h2 className="text-lg font-medium tracking-tight text-foreground">
                      <Link href={`/hypotheses/${hypothesis.id}`} className="hover:text-accent">
                        {hypothesis.title}
                      </Link>
                    </h2>
                    <p className="mt-2 text-sm leading-6 text-muted">{hypothesis.statement}</p>
                    <p className="mt-2 text-sm text-quiet">
                      Question: {hypothesis.question.title}
                    </p>
                    {hypothesis.rationale ? (
                      <p className="mt-2 text-sm leading-6 text-muted">{hypothesis.rationale}</p>
                    ) : null}
                    {hypothesis.scope ? (
                      <p className="mt-2 text-sm leading-6 text-quiet">Scope: {hypothesis.scope}</p>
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
                    {statusLabel(hypothesis.status)}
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
