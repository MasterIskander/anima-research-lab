export const registers = [
  {
    slug: "programmes",
    label: "Programmes",
    statement: "No research programmes are registered yet.",
  },
  {
    slug: "projects",
    label: "Research Projects",
    statement: "No research projects yet.",
  },
  {
    slug: "questions",
    label: "Research Questions",
    statement: "No research questions recorded yet.",
  },
  {
    slug: "hypotheses",
    label: "Hypotheses",
    statement: "No hypotheses registered yet.",
  },
  {
    slug: "claims",
    label: "Claims",
    statement: "No claims registered yet.",
  },
  {
    slug: "runs",
    label: "Research Runs",
    statement: "No research runs yet.",
  },
  {
    slug: "agents",
    label: "Agents",
    statement: "No agents registered yet.",
  },
  {
    slug: "evidence",
    label: "Evidence",
    statement: "No evidence registered yet.",
  },
  {
    slug: "reports",
    label: "Reports",
    statement: "No research reports yet.",
  },
  {
    slug: "events",
    label: "Observatory Events",
    statement: "The event ledger exists, but no events have yet been recorded.",
  },
] as const;

export type RegisterSlug = (typeof registers)[number]["slug"];
