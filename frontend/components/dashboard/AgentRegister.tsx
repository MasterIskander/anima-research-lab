import { Ruled, RuledCell } from "@/components/ui/Ruled";
import { getAgents } from "@/lib/api";
import { agentLoadErrorText, agentStatusLabel, emptyAgentsText, roleStatusLabel } from "@/lib/agents";

export async function AgentRegister() {
  const result = await getAgents();

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-2xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Observatory
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">Agents</h1>
        <p className="mt-3 text-sm leading-6 text-muted">
          An agent is a laboratory participant. This page does not choose a model or a provider.
        </p>
      </header>
      {!result.ok ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">{agentLoadErrorText}</p>
        </div>
      ) : null}
      {result.ok && result.items.length === 0 ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">{emptyAgentsText}</p>
        </div>
      ) : null}
      {result.ok && result.items.length > 0 ? (
        <Ruled>
          {result.items.map((agent) => {
            return (
              <RuledCell key={agent.id}>
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="max-w-2xl">
                    <h2 className="text-lg font-medium tracking-tight text-foreground">
                      {agent.display_name}
                    </h2>
                    <p className="mt-2 font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
                      {agent.slug} · {agent.agent_type}
                    </p>
                    {agent.description ? (
                      <p className="mt-2 text-sm leading-6 text-muted">{agent.description}</p>
                    ) : null}
                    {agent.assignments.length > 0 ? (
                      <ul className="mt-3 flex flex-col gap-1">
                        {agent.assignments.map((assignment) => (
                          <li key={assignment.id} className="text-sm text-muted">
                            {assignment.role.title} · {assignment.role.role_key} v
                            {assignment.role.version} · {roleStatusLabel(assignment.role.status)}
                            {assignment.revoked_at ? " · revoked" : ""}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="mt-3 text-sm text-quiet">No role assignment recorded.</p>
                    )}
                  </div>
                  <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
                    {agentStatusLabel(agent.status)}
                  </p>
                </div>
              </RuledCell>
            );
          })}
        </Ruled>
      ) : null}
    </div>
  );
}
