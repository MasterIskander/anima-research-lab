import {
  Bot,
  CircleHelp,
  FileText,
  GitBranch,
  FolderOpen,
  Layers,
  Route,
  Scale,
  ScrollText,
  Telescope,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

import { registers, type RegisterSlug } from "@/lib/sections";

const registerIcons: Record<RegisterSlug, LucideIcon> = {
  programmes: Layers,
  projects: FolderOpen,
  questions: CircleHelp,
  hypotheses: GitBranch,
  runs: Route,
  agents: Bot,
  evidence: Scale,
  reports: FileText,
  events: ScrollText,
};

export type NavItem = {
  href: string;
  label: string;
  icon: LucideIcon;
};

export const navigation: NavItem[] = [
  { href: "/", label: "Overview", icon: Telescope },
  ...registers.map((register) => ({
    href: `/${register.slug}`,
    label: register.label,
    icon: registerIcons[register.slug],
  })),
];
