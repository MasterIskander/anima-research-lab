import { Ruled, RuledCell } from "@/components/ui/Ruled";
import { getRoles } from "@/lib/api";
import { agentStatusLabel, roleDefinitionsNote, roleLoadErrorText, roleStatusLabel } from "@/lib/agents";

export async function RoleRegister() {
  const result = await getRoles();

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-2xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Observatory
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">Roles</h1>
        <p className="mt-3 text-sm leading-6 text-muted">{roleDefinitionsNote}</p>
      </header>
      {!result.ok ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">{roleLoadErrorText}</p>
        </div>
      ) : null}
      {result.ok && result.items.length === 0 ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">No role definitions recorded yet.</p>
        </div>
      ) : null}
      {result.ok && result.items.length > 0 ? (
        <Ruled>
          {result.items.map((role) => {
            const holders = role.assignments.filter((assignment) => assignment.revoked_at === null);
            return (
              <RuledCell key={role.id}>
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="max-w-2xl">
                    <h2 className="text-lg font-medium tracking-tight text-foreground">{role.title}</h2>
                    <p className="mt-2 font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
                      {role.role_key} · version {role.version}
                    </p>
                    <p className="mt-2 text-sm leading-6 text-muted">{role.description}</p>
                    <h3 className="mt-4 text-sm font-medium text-foreground">Responsibilities</h3>
                    <ul className="mt-2 flex flex-col gap-1">
                      {role.responsibilities.map((item) => (
                        <li key={item} className="text-sm leading-6 text-muted">
                          {item}
                        </li>
                      ))}
                    </ul>
                    <h3 className="mt-4 text-sm font-medium text-foreground">Constraints</h3>
                    <ul className="mt-2 flex flex-col gap-1">
                      {role.constraints.map((item) => (
                        <li key={item} className="text-sm leading-6 text-muted">
                          {item}
                        </li>
                      ))}
                    </ul>
                    {holders.length > 0 ? (
                      <ul className="mt-4 flex flex-col gap-1">
                        {holders.map((assignment) => (
                          <li key={assignment.id} className="text-sm text-muted">
                            {assignment.agent.display_name} · {assignment.agent.slug} ·{" "}
                            {agentStatusLabel(assignment.agent.status)}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="mt-4 text-sm text-quiet">No agent holds this role version.</p>
                    )}
                  </div>
                  <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
                    {roleStatusLabel(role.status)}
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
