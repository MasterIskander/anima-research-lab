import Link from "next/link";

import { Ruled, RuledCell } from "@/components/ui/Ruled";
import { priorityLabel, statusLabel, statusTone, type ResearchQuestion } from "@/lib/registry";

function toneClass(tone: "caution" | "accent" | "quiet"): string {
  if (tone === "caution") {
    return "text-caution";
  }
  if (tone === "accent") {
    return "text-accent";
  }
  return "text-quiet";
}

export function QuestionList({ questions }: { questions: ResearchQuestion[] }) {
  return (
    <Ruled>
      {questions.map((question) => {
        const tone = statusTone(question.status);
        return (
          <RuledCell key={question.id}>
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div className="max-w-2xl">
                <h2 className="text-lg font-medium tracking-tight text-foreground">
                  <Link href={`/questions/${question.id}`} className="hover:text-accent">
                    {question.title}
                  </Link>
                </h2>
                <p className="mt-2 text-sm leading-6 text-muted">{question.description}</p>
              </div>
              <p className={`font-mono text-[11px] uppercase tracking-[0.14em] ${toneClass(tone)}`}>
                {statusLabel(question.status)}
                <span className="mt-1 block normal-case tracking-normal text-quiet">
                  {priorityLabel(question.priority)} priority
                </span>
              </p>
            </div>
          </RuledCell>
        );
      })}
    </Ruled>
  );
}
