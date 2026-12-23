import type { Metadata } from "next";

import { AgentManagement } from "./AgentManagement";
import { getAgents, getModelProfiles, getRoles } from "@/lib/api";

export const metadata: Metadata = {
  title: "Agents",
};

export default async function AgentsPage() {
  const [agents, roles, profiles] = await Promise.all([
    getAgents(),
    getRoles(),
    getModelProfiles(),
  ]);

  return (
    <AgentManagement
      initialAgents={agents.ok ? agents.items : []}
      loadError={!agents.ok}
      roles={roles.ok ? roles.items.filter((role) => role.status === "active") : []}
      profiles={profiles.ok ? profiles.items : []}
    />
  );
}
