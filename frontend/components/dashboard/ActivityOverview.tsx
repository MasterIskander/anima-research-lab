import Link from "next/link";

import { SectionHeading } from "@/components/dashboard/SectionHeading";
import { Ruled, RuledCell } from "@/components/ui/Ruled";
import {
  claimCountText,
  evidenceCountText,
  hypothesisCountText,
  questionCountText,
} from "@/lib/registry";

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
    title: "Recent research events",
    message: "No research events recorded yet.",
  },
] as const;

export function ActivityOverview({
  questionCount,
  hypothesisCount,
  claimCount,
  evidenceCount,
}: {
  questionCount: number | null;
  hypothesisCount: number | null;
  claimCount: number | null;
  evidenceCount: number | null;
}) {
  const questionMessage =
    questionCount === null
      ? "The observatory could not load research questions."
      : questionCountText(questionCount);
  const hypothesisMessage =
    hypothesisCount === null
      ? "The observatory could not load hypotheses."
      : hypothesisCountText(hypothesisCount);
  const claimMessage =
    claimCount === null ? "The observatory could not load claims." : claimCountText(claimCount);
  const evidenceMessage =
    evidenceCount === null
      ? "The observatory could not load evidence."
      : evidenceCountText(evidenceCount);

  return (
    <section aria-labelledby="research-activity">
      <SectionHeading id="research-activity" title="Research activity" />
      <p className="mb-3 max-w-2xl text-sm leading-6 text-muted">
        Registers stay empty until the laboratory records them.
      </p>
      <Ruled columnsClassName="sm:grid-cols-2">
        {registers.slice(0, 2).map((register) => (
          <RuledCell key={register.title}>
            <h3 className="text-sm font-medium text-foreground">{register.title}</h3>
            <p className="mt-2 text-sm leading-6 text-muted">{register.message}</p>
          </RuledCell>
        ))}
        <RuledCell>
          <h3 className="text-sm font-medium text-foreground">Research questions</h3>
          <p className="mt-2 text-sm leading-6 text-muted">{questionMessage}</p>
          {questionCount !== null ? (
            <Link href="/questions" className="mt-3 inline-block text-sm text-accent">
              View questions
            </Link>
          ) : null}
        </RuledCell>
        <RuledCell>
          <h3 className="text-sm font-medium text-foreground">Hypotheses</h3>
          <p className="mt-2 text-sm leading-6 text-muted">{hypothesisMessage}</p>
          {hypothesisCount !== null ? (
            <Link href="/hypotheses" className="mt-3 inline-block text-sm text-accent">
              View hypotheses
            </Link>
          ) : null}
        </RuledCell>
        <RuledCell>
          <h3 className="text-sm font-medium text-foreground">Claims</h3>
          <p className="mt-2 text-sm leading-6 text-muted">{claimMessage}</p>
          {claimCount !== null ? (
            <Link href="/claims" className="mt-3 inline-block text-sm text-accent">
              View claims
            </Link>
          ) : null}
        </RuledCell>
        <RuledCell>
          <h3 className="text-sm font-medium text-foreground">Evidence</h3>
          <p className="mt-2 text-sm leading-6 text-muted">{evidenceMessage}</p>
          {evidenceCount !== null ? (
            <Link href="/evidence" className="mt-3 inline-block text-sm text-accent">
              View evidence
            </Link>
          ) : null}
        </RuledCell>
        <RuledCell>
          <h3 className="text-sm font-medium text-foreground">{registers[2].title}</h3>
          <p className="mt-2 text-sm leading-6 text-muted">{registers[2].message}</p>
        </RuledCell>
      </Ruled>
    </section>
  );
}
