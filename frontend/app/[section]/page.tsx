import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { PendingSection } from "@/components/dashboard/PendingSection";
import { ProgrammeRegister } from "@/components/dashboard/ProgrammeRegister";
import { ProjectRegister } from "@/components/dashboard/ProjectRegister";
import { ClaimRegister } from "@/components/dashboard/ClaimRegister";
import { EvidenceRegister } from "@/components/dashboard/EvidenceRegister";
import { HypothesisRegister } from "@/components/dashboard/HypothesisRegister";
import { QuestionRegister } from "@/components/dashboard/QuestionRegister";
import { registers } from "@/lib/sections";

type SectionParams = {
  params: Promise<{ section: string }>;
};

function findRegister(section: string) {
  return registers.find((register) => register.slug === section);
}

export function generateStaticParams() {
  return registers.map((register) => ({ section: register.slug }));
}

export const dynamicParams = false;

export async function generateMetadata({ params }: SectionParams): Promise<Metadata> {
  const { section } = await params;
  const register = findRegister(section);

  return {
    title: register?.label ?? "Observatory",
  };
}

export default async function RegisterPage({ params }: SectionParams) {
  const { section } = await params;
  const register = findRegister(section);

  if (!register) {
    notFound();
  }

  if (register.slug === "programmes") {
    return <ProgrammeRegister />;
  }

  if (register.slug === "projects") {
    return <ProjectRegister />;
  }

  if (register.slug === "questions") {
    return <QuestionRegister />;
  }

  if (register.slug === "hypotheses") {
    return <HypothesisRegister />;
  }

  if (register.slug === "claims") {
    return <ClaimRegister />;
  }

  if (register.slug === "evidence") {
    return <EvidenceRegister />;
  }

  return <PendingSection title={register.label} statement={register.statement} />;
}
