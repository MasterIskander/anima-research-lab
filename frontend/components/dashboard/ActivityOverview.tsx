import Link from "next/link";

import { SectionHeading } from "@/components/dashboard/SectionHeading";
import { Ruled, RuledCell } from "@/components/ui/Ruled";
import { eventCountText, eventLoadErrorText } from "@/lib/events";
import {
  claimCountText,
  evidenceCountText,
  hypothesisCountText,
  questionCountText,
} from "@/lib/registry";
import { agentCountText, agentLoadErrorText } from "@/lib/agents";
import { profileCountText, profileLoadErrorText } from "@/lib/profiles";
import { runCountText, runLoadErrorText } from "@/lib/runs";

export function ActivityOverview({
  questionCount,
  hypothesisCount,
  claimCount,
  evidenceCount,
  eventCount,
  runCount,
  agentCount,
  profileCount,
}: {
  questionCount: number | null;
  hypothesisCount: number | null;
  claimCount: number | null;
  evidenceCount: number | null;
  eventCount: number | null;
  runCount: number | null;
  agentCount: number | null;
  profileCount: number | null;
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
  const eventMessage = eventCount === null ? eventLoadErrorText : eventCountText(eventCount);
  const runMessage = runCount === null ? runLoadErrorText : runCountText(runCount);
  const agentMessage = agentCount === null ? agentLoadErrorText : agentCountText(agentCount);
  const profileMessage = profileCount === null ? profileLoadErrorText : profileCountText(profileCount);

  return (
    <section aria-labelledby="research-activity">
      <SectionHeading id="research-activity" title="Research activity" />
      <p className="mb-3 max-w-2xl text-sm leading-6 text-muted">
        Registers stay empty until the laboratory records them.
      </p>
      <Ruled columnsClassName="sm:grid-cols-2">
        <RuledCell>
          <h3 className="text-sm font-medium text-foreground">Active research runs</h3>
          <p className="mt-2 text-sm leading-6 text-muted">{runMessage}</p>
          {runCount !== null ? (
            <Link href="/runs" className="mt-3 inline-block text-sm text-accent">
              View runs
            </Link>
          ) : null}
        </RuledCell>
        <RuledCell>
          <h3 className="text-sm font-medium text-foreground">Registered agents</h3>
          <p className="mt-2 text-sm leading-6 text-muted">{agentMessage}</p>
          {agentCount !== null ? (
            <Link href="/agents" className="mt-3 inline-block text-sm text-accent">
              View agents
            </Link>
          ) : null}
        </RuledCell>
        <RuledCell>
          <h3 className="text-sm font-medium text-foreground">Model profiles</h3>
          <p className="mt-2 text-sm leading-6 text-muted">{profileMessage}</p>
          {profileCount !== null ? (
            <Link href="/model-profiles" className="mt-3 inline-block text-sm text-accent">
              View model profiles
            </Link>
          ) : null}
        </RuledCell>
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
          <h3 className="text-sm font-medium text-foreground">Recent research events</h3>
          <p className="mt-2 text-sm leading-6 text-muted">{eventMessage}</p>
          {eventCount !== null ? (
            <Link href="/events" className="mt-3 inline-block text-sm text-accent">
              View events
            </Link>
          ) : null}
        </RuledCell>
      </Ruled>
    </section>
  );
}
