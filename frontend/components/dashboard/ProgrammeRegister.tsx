import { Ruled, RuledCell } from "@/components/ui/Ruled";
import { getProgrammes } from "@/lib/api";
import { statusLabel, statusTone } from "@/lib/registry";

export async function ProgrammeRegister() {
  const result = await getProgrammes();

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-2xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Observatory
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">Programmes</h1>
      </header>
      {!result.ok ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">
            The observatory could not load research programmes.
          </p>
        </div>
      ) : null}
      {result.ok && result.items.length === 0 ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">
            No research programmes are registered yet.
          </p>
        </div>
      ) : null}
      {result.ok && result.items.length > 0 ? (
        <Ruled>
          {result.items.map((programme) => {
            const tone = statusTone(programme.status);
            return (
              <RuledCell key={programme.id}>
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="max-w-2xl">
                    <h2 className="text-lg font-medium tracking-tight text-foreground">
                      {programme.title}
                    </h2>
                    <p className="mt-2 text-sm leading-6 text-muted">{programme.description}</p>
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
                    {statusLabel(programme.status)}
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
