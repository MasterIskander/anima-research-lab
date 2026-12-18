import {
  Bot,
  CircleHelp,
  FileSearch,
  FileText,
  GitBranch,
  FolderOpen,
  Library,
  Layers,
  Route,
  ScrollText,
  Telescope,
  Users,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

import { registers, type RegisterSlug } from "@/lib/sections";

const registerIcons: Record<RegisterSlug, LucideIcon> = {
  programmes: Layers,
  projects: FolderOpen,
  questions: CircleHelp,
  hypotheses: GitBranch,
  claims: FileSearch,
  evidence: Library,
  runs: Route,
  agents: Bot,
  roles: Users,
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
