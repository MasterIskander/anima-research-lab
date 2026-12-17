import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { getQuestion, getQuestionHypotheses } from "@/lib/api";
import { hypothesisCountText, isRegistryId, priorityLabel, statusLabel, statusTone } from "@/lib/registry";

type QuestionPageProps = {
  params: Promise<{ questionId: string }>;
};

export const metadata: Metadata = {
  title: "Research Question",
};

export default async function QuestionDetailPage({ params }: QuestionPageProps) {
  const { questionId } = await params;
  if (!isRegistryId(questionId)) {
    notFound();
  }

  const question = await getQuestion(questionId);
  if (!question.ok) {
    if (question.status === 404) {
      notFound();
    }
    return (
      <div className="mx-auto w-full max-w-6xl border border-line bg-surface px-5 py-5">
        <p className="text-sm leading-6 text-muted">
          The observatory could not load this research question.
        </p>
      </div>
    );
  }

  const hypotheses = await getQuestionHypotheses(questionId);
  const tone = statusTone(question.record.status);
  const hypothesisMessage = hypotheses.ok
    ? hypothesisCountText(hypotheses.items.length)
    : "The observatory could not load hypotheses.";

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-3xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Research question
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">
          {question.record.title}
        </h1>
        <p className="mt-3 text-sm leading-6 text-muted">{question.record.description}</p>
        <p
          className={`mt-4 font-mono text-[11px] uppercase tracking-[0.14em] ${
            tone === "caution" ? "text-caution" : tone === "accent" ? "text-accent" : "text-quiet"
          }`}
        >
          {statusLabel(question.record.status)}
          <span className="ml-3 normal-case tracking-normal text-quiet">
            {priorityLabel(question.record.priority)} priority
          </span>
        </p>
      </header>
      <section aria-labelledby="question-hypotheses" className="max-w-3xl">
        <h2
          id="question-hypotheses"
          className="mb-3 font-mono text-[11px] uppercase tracking-[0.16em] text-quiet"
        >
          Hypotheses
        </h2>
        <div className="border border-line bg-surface px-5 py-5">
          <p className="text-sm leading-6 text-muted">{hypothesisMessage}</p>
          {hypotheses.ok && hypotheses.items.length === 0 ? (
            <p className="mt-2 text-sm leading-6 text-quiet">
              Competing hypotheses will be registered as research progresses. Registration does
              not mean a hypothesis has been accepted.
            </p>
          ) : null}
          {hypotheses.ok && hypotheses.items.length > 0 ? (
            <ul className="mt-4 flex flex-col gap-3">
              {hypotheses.items.map((hypothesis) => (
                <li key={hypothesis.id}>
                  <Link href={`/hypotheses/${hypothesis.id}`} className="text-sm text-foreground hover:text-accent">
                    {hypothesis.title}
                  </Link>
                  <p className="mt-1 font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
                    {statusLabel(hypothesis.status)}
                  </p>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      </section>
      <div className="flex flex-col gap-2 text-sm">
        <Link href={`/projects/${question.record.project_id}`} className="text-accent">
          Open the project
        </Link>
        <Link href="/questions" className="text-accent">
          All research questions
        </Link>
      </div>
    </div>
  );
}
