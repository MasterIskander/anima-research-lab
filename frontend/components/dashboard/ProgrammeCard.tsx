import { SectionHeading } from "@/components/dashboard/SectionHeading";
import { Ruled, RuledCell } from "@/components/ui/Ruled";
import { statusLabel, statusTone, type ResearchProgramme } from "@/lib/registry";

type ProgrammeCardProps = {
  programme: ResearchProgramme | null;
  error: boolean;
};

function chipClass(tone: "caution" | "accent" | "quiet"): string {
  if (tone === "caution") {
    return "border-caution/40 bg-caution-soft text-caution";
  }
  if (tone === "accent") {
    return "border-accent/40 text-accent";
  }
  return "border-line text-quiet";
}

export function ProgrammeCard({ programme, error }: ProgrammeCardProps) {
  const tone = programme ? statusTone(programme.status) : "quiet";
  const stripeClassName =
    tone === "caution" ? "bg-caution" : tone === "accent" ? "bg-accent" : undefined;

  return (
    <section aria-labelledby="research-programme">
      <SectionHeading id="research-programme" title="Research programme" />
      <Ruled stripeClassName={programme ? stripeClassName : undefined}>
        <RuledCell className="px-5 py-5 md:px-6 md:py-6" >
          {error ? (
            <p className="text-sm leading-6 text-muted">
              The observatory could not load research programmes.
            </p>
          ) : null}
          {!error && programme === null ? (
            <p className="text-sm leading-6 text-muted">
              No research programmes are registered yet.
            </p>
          ) : null}
          {!error && programme ? (
            <div data-programme-id={programme.id}>
              <div className="flex flex-col gap-6 sm:flex-row sm:items-start sm:justify-between">
                <div className="max-w-2xl">
                  <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
                    {programme.slug === "project-sentience"
                      ? "Designated programme"
                      : "Registered programme"}
                  </p>
                  <h3 className="mt-2 text-2xl font-medium tracking-tight text-foreground">
                    {programme.title}
                  </h3>
                  <p className="mt-3 text-sm leading-6 text-pretty text-muted">
                    {programme.description}
                  </p>
                </div>
                <p
                  className={`inline-flex w-fit items-center gap-2 border px-2.5 py-1 font-mono text-[11px] uppercase tracking-[0.14em] ${chipClass(tone)}`}
                >
                  <span
                    className={`size-1.5 ${tone === "caution" ? "bg-caution" : tone === "accent" ? "bg-accent" : "bg-quiet"}`}
                    aria-hidden="true"
                  />
                  {statusLabel(programme.status)}
                </p>
              </div>
              {programme.status === "preparing" ? (
                <p className="mt-6 border-t border-line pt-4 text-sm text-muted">
                  No research runs have been started.
                </p>
              ) : null}
            </div>
          ) : null}
        </RuledCell>
      </Ruled>
    </section>
  );
}
