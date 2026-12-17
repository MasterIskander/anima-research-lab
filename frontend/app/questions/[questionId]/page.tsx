import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { getQuestion } from "@/lib/api";
import { isRegistryId, priorityLabel, statusLabel, statusTone } from "@/lib/registry";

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

  const tone = statusTone(question.record.status);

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
