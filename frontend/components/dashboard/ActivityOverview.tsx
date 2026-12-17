import { SectionHeading } from "@/components/dashboard/SectionHeading";
import { Ruled, RuledCell } from "@/components/ui/Ruled";

const registers = [
  {
    title: "Active research runs",
    message: "No research runs yet.",
  },
  {
    title: "Registered agents",
    message: "No agents registered yet.",
  },
  {
    title: "Open research questions",
    message: "No research questions recorded yet.",
  },
  {
    title: "Recent research events",
    message: "No research events recorded yet.",
  },
] as const;

export function ActivityOverview() {
  return (
    <section aria-labelledby="research-activity">
      <SectionHeading id="research-activity" title="Research activity" />
      <p className="mb-3 max-w-2xl text-sm leading-6 text-muted">
        Registers stay empty until the laboratory records them.
      </p>
      <Ruled columnsClassName="sm:grid-cols-2">
        {registers.map((register) => (
          <RuledCell key={register.title}>
            <h3 className="text-sm font-medium text-foreground">{register.title}</h3>
            <p className="mt-2 text-sm leading-6 text-muted">{register.message}</p>
          </RuledCell>
        ))}
      </Ruled>
    </section>
  );
}
