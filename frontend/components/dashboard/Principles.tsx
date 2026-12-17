import { SectionHeading } from "@/components/dashboard/SectionHeading";
import { Ruled, RuledCell } from "@/components/ui/Ruled";

const principles = [
  {
    title: "Epistemic neutrality",
    text: "No predetermined research conclusions.",
  },
  {
    title: "Reproducibility",
    text: "Research runs preserve inputs, versions, and parameters.",
  },
  {
    title: "Evidence provenance",
    text: "Claims, evidence, sources, and decisions retain provenance.",
  },
  {
    title: "Adversarial critique",
    text: "Important claims must face independent criticism.",
  },
  {
    title: "Human accountability",
    text: "Publication and consequential external actions require approval.",
  },
] as const;

export function Principles() {
  return (
    <section aria-labelledby="research-principles">
      <SectionHeading id="research-principles" title="Research principles" />
      <Ruled>
        {principles.map((principle) => (
          <RuledCell
            key={principle.title}
            className="flex flex-col gap-1 sm:flex-row sm:items-baseline sm:justify-between sm:gap-8"
          >
            <h3 className="text-sm font-medium text-foreground">{principle.title}</h3>
            <p className="max-w-xl text-sm leading-6 text-muted sm:text-right">{principle.text}</p>
          </RuledCell>
        ))}
      </Ruled>
    </section>
  );
}
