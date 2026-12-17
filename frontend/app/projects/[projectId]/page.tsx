import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { QuestionList } from "@/components/dashboard/QuestionList";
import { getClaims, getProject, getProjectQuestions } from "@/lib/api";
import { claimCountText, isRegistryId, statusLabel, statusTone } from "@/lib/registry";

type ProjectPageProps = {
  params: Promise<{ projectId: string }>;
};

export const metadata: Metadata = {
  title: "Research Project",
};

export default async function ProjectDetailPage({ params }: ProjectPageProps) {
  const { projectId } = await params;
  if (!isRegistryId(projectId)) {
    notFound();
  }

  const project = await getProject(projectId);
  if (!project.ok) {
    if (project.status === 404) {
      notFound();
    }
    return (
      <div className="mx-auto w-full max-w-6xl border border-line bg-surface px-5 py-5">
        <p className="text-sm leading-6 text-muted">
          The observatory could not load this research project.
        </p>
      </div>
    );
  }

  const [questions, claims] = await Promise.all([
    getProjectQuestions(projectId),
    getClaims(),
  ]);
  const tone = statusTone(project.record.status);
  const claimCount =
    questions.ok && claims.ok
      ? claims.items.filter((claim) =>
          questions.items.some((question) => question.id === claim.question_id),
        ).length
      : null;

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-2xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Research project
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">
          {project.record.title}
        </h1>
        <p className="mt-3 text-sm leading-6 text-muted">{project.record.description}</p>
        <p
          className={`mt-4 font-mono text-[11px] uppercase tracking-[0.14em] ${
            tone === "caution" ? "text-caution" : tone === "accent" ? "text-accent" : "text-quiet"
          }`}
        >
          {statusLabel(project.record.status)}
        </p>
        <p className="mt-3 text-sm leading-6 text-muted">
          {claimCount === null ? "The observatory could not load claims." : claimCountText(claimCount)}
        </p>
      </header>
      <section aria-labelledby="project-questions">
        <h2
          id="project-questions"
          className="mb-3 font-mono text-[11px] uppercase tracking-[0.16em] text-quiet"
        >
          Research questions
        </h2>
        {!questions.ok ? (
          <div className="border border-line bg-surface px-5 py-5">
            <p className="text-sm leading-6 text-muted">
              The observatory could not load research questions.
            </p>
          </div>
        ) : null}
        {questions.ok && questions.items.length === 0 ? (
          <div className="border border-line bg-surface px-5 py-5">
            <p className="text-sm leading-6 text-muted">No research questions recorded yet.</p>
          </div>
        ) : null}
        {questions.ok && questions.items.length > 0 ? (
          <QuestionList questions={questions.items} />
        ) : null}
      </section>
      <Link href="/projects" className="text-sm text-accent">
        All research projects
      </Link>
    </div>
  );
}
