import { QuestionList } from "@/components/dashboard/QuestionList";
import { getQuestions } from "@/lib/api";

export async function QuestionRegister() {
  const result = await getQuestions();

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-2xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Observatory
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">
          Research Questions
        </h1>
      </header>
      {!result.ok ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">
            The observatory could not load research questions.
          </p>
        </div>
      ) : null}
      {result.ok && result.items.length === 0 ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">
            No research questions recorded yet.
          </p>
        </div>
      ) : null}
      {result.ok && result.items.length > 0 ? <QuestionList questions={result.items} /> : null}
    </div>
  );
}
