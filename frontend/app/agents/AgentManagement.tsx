"use client";

import { useMemo, useState } from "react";

import { Ruled, RuledCell } from "@/components/ui/Ruled";
import {
  agentFormIsValid,
  createAgentPayload,
  validateAgentForm,
  type AgentFormErrors,
  type AgentFormValues,
} from "@/lib/agent-management";
import {
  activeAssignments,
  activeRoleTitle,
  agentLoadErrorText,
  agentOriginLabel,
  agentStatusLabel,
  emptyAgentsText,
  parseAgent,
  type ResearchAgent,
  type ResearchRole,
} from "@/lib/agents";
import type { ModelProfile } from "@/lib/profiles";

const emptyForm: AgentFormValues = {
  display_name: "",
  description: "",
  role_id: "",
  model_profile_id: "",
};

export function AgentManagement({
  initialAgents,
  loadError,
  roles,
  profiles,
}: {
  initialAgents: ResearchAgent[];
  loadError: boolean;
  roles: ResearchRole[];
  profiles: ModelProfile[];
}) {
  const [agents, setAgents] = useState(initialAgents);
  const [form, setForm] = useState<AgentFormValues>(emptyForm);
  const [errors, setErrors] = useState<AgentFormErrors>({});
  const [editingId, setEditingId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const editing = agents.find((agent) => agent.id === editingId) ?? null;
  const editingProfiles = useMemo(
    () => profiles.filter((profile) => profile.agent_id === editingId && profile.status === "active"),
    [editingId, profiles],
  );

  async function refreshAgents() {
    const response = await fetch("/api/v1/agents", { cache: "no-store" });
    if (!response.ok) {
      throw new Error(agentLoadErrorText);
    }
    const body = (await response.json()) as { items?: unknown };
    if (!Array.isArray(body.items)) {
      throw new Error(agentLoadErrorText);
    }
    const parsed = body.items.map((item) => parseAgent(item));
    if (parsed.some((item) => item === null)) {
      throw new Error(agentLoadErrorText);
    }
    setAgents(parsed as ResearchAgent[]);
  }

  async function submitForm() {
    const nextErrors = validateAgentForm(form);
    setErrors(nextErrors);
    if (!agentFormIsValid(nextErrors)) {
      return;
    }
    setPending(true);
    setFormError(null);
    setNotice(null);
    try {
      const payload = createAgentPayload(form);
      const response = await fetch(editing ? `/api/v1/agents/${editing.id}` : "/api/v1/agents", {
        method: editing ? "PATCH" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(
          editing
            ? {
                display_name: payload.display_name,
                description: payload.description,
                role_id: payload.role_id,
                model_profile_id: payload.model_profile_id,
              }
            : payload,
        ),
      });
      const body = (await response.json()) as { detail?: string };
      if (!response.ok) {
        throw new Error(typeof body.detail === "string" ? body.detail : "The agent could not be saved.");
      }
      await refreshAgents();
      setNotice(editing ? "Agent updated." : "Agent created.");
      setForm(emptyForm);
      setEditingId(null);
    } catch (error) {
      setFormError(error instanceof Error ? error.message : "The agent could not be saved.");
    } finally {
      setPending(false);
    }
  }

  async function changeStatus(agent: ResearchAgent, action: "deactivate" | "activate") {
    setPending(true);
    setFormError(null);
    setNotice(null);
    try {
      const response = await fetch(`/api/v1/agents/${agent.id}/${action}`, { method: "POST" });
      const body = (await response.json()) as { detail?: string };
      if (!response.ok) {
        throw new Error(typeof body.detail === "string" ? body.detail : "The agent status could not be changed.");
      }
      await refreshAgents();
      setNotice(action === "deactivate" ? "Agent deactivated." : "Agent activated.");
    } catch (error) {
      setFormError(error instanceof Error ? error.message : "The agent status could not be changed.");
    } finally {
      setPending(false);
    }
  }

  function startEdit(agent: ResearchAgent) {
    const active = activeAssignments(agent.assignments)[0];
    setEditingId(agent.id);
    setForm({
      display_name: agent.display_name,
      description: agent.description ?? "",
      role_id: active?.role.id ?? "",
      model_profile_id: agent.default_model_profile?.id ?? "",
    });
    setErrors({});
    setNotice(null);
    setFormError(null);
  }

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-2xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">Laboratory</p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">Research agents</h1>
        <p className="mt-3 text-sm leading-6 text-muted">
          An agent is a research participant with a name, a role, and an optional model profile.
          The role is not the model. System agents used by the demonstration stay protected.
        </p>
      </header>

      {loadError ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">{agentLoadErrorText}</p>
        </div>
      ) : null}

      <section aria-label="Create or edit an agent" className="border border-line bg-surface px-5 py-5">
        <h2 className="text-lg font-medium tracking-tight text-foreground">
          {editing ? `Edit ${editing.display_name}` : "Create a laboratory agent"}
        </h2>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-muted">
          Choose a research role. A model profile can stay empty until a provider is connected.
        </p>
        <form
          className="mt-4 grid gap-4 md:grid-cols-2"
          onSubmit={(event) => {
            event.preventDefault();
            void submitForm();
          }}
        >
          <label className="flex flex-col gap-2 text-sm text-foreground">
            Name
            <input
              className="border border-line bg-background px-3 py-2"
              value={form.display_name}
              onChange={(event) => setForm((current) => ({ ...current, display_name: event.target.value }))}
            />
            {errors.display_name ? <span className="text-critical">{errors.display_name}</span> : null}
          </label>
          <label className="flex flex-col gap-2 text-sm text-foreground">
            Role
            <select
              className="border border-line bg-background px-3 py-2"
              value={form.role_id}
              onChange={(event) => setForm((current) => ({ ...current, role_id: event.target.value }))}
            >
              <option value="">Choose a role</option>
              {roles.map((role) => (
                <option key={role.id} value={role.id}>
                  {role.title} · v{role.version}
                </option>
              ))}
            </select>
            {errors.role_id ? <span className="text-critical">{errors.role_id}</span> : null}
          </label>
          <label className="flex flex-col gap-2 text-sm text-foreground md:col-span-2">
            Description
            <textarea
              className="min-h-24 border border-line bg-background px-3 py-2"
              value={form.description}
              onChange={(event) => setForm((current) => ({ ...current, description: event.target.value }))}
            />
            {errors.description ? <span className="text-critical">{errors.description}</span> : null}
          </label>
          <label className="flex flex-col gap-2 text-sm text-foreground md:col-span-2">
            Model profile
            <select
              className="border border-line bg-background px-3 py-2"
              value={form.model_profile_id}
              onChange={(event) =>
                setForm((current) => ({ ...current, model_profile_id: event.target.value }))
              }
              disabled={!editing}
            >
              <option value="">No model profile assigned</option>
              {editingProfiles.map((profile) => (
                <option key={profile.id} value={profile.id}>
                  {profile.display_name} · {profile.provider_key} · {profile.model_key}
                </option>
              ))}
            </select>
            {errors.model_profile_id ? <span className="text-critical">{errors.model_profile_id}</span> : null}
          </label>
          <div className="flex flex-wrap gap-3 md:col-span-2">
            <button
              type="submit"
              disabled={pending}
              className="border border-line bg-foreground px-4 py-2 text-sm text-background"
            >
              {editing ? "Save changes" : "Create agent"}
            </button>
            {editing ? (
              <button
                type="button"
                className="border border-line px-4 py-2 text-sm"
                onClick={() => {
                  setEditingId(null);
                  setForm(emptyForm);
                  setErrors({});
                }}
              >
                Cancel
              </button>
            ) : null}
          </div>
        </form>
        {notice ? <p className="mt-4 text-sm text-foreground">{notice}</p> : null}
        {formError ? <p className="mt-4 text-sm text-critical">{formError}</p> : null}
      </section>

      {!loadError && agents.length === 0 ? (
        <div className="border border-line bg-surface px-5 py-5">
          <p className="max-w-2xl text-sm leading-6 text-muted">{emptyAgentsText}</p>
        </div>
      ) : null}

      {agents.length > 0 ? (
        <Ruled>
          {agents.map((agent) => (
            <RuledCell key={agent.id}>
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="max-w-2xl">
                  <h2 className="text-lg font-medium tracking-tight text-foreground">{agent.display_name}</h2>
                  <p className="mt-2 font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
                    {agentOriginLabel(agent.origin)} · {activeRoleTitle(agent) ?? "No role assigned"}
                  </p>
                  {agent.description ? (
                    <p className="mt-2 text-sm leading-6 text-muted">{agent.description}</p>
                  ) : null}
                  <p className="mt-3 text-sm text-muted">
                    {agent.default_model_profile
                      ? `${agent.default_model_profile.display_name} · ${agent.default_model_profile.provider_key} · ${agent.default_model_profile.model_key}`
                      : "No model profile assigned."}
                  </p>
                </div>
                <div className="flex flex-col items-start gap-2">
                  <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
                    {agentStatusLabel(agent.status)}
                  </p>
                  {agent.origin === "laboratory" ? (
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        className="border border-line px-3 py-1 text-sm"
                        onClick={() => startEdit(agent)}
                      >
                        Edit
                      </button>
                      {agent.status === "active" ? (
                        <button
                          type="button"
                          className="border border-line px-3 py-1 text-sm"
                          onClick={() => void changeStatus(agent, "deactivate")}
                        >
                          Deactivate
                        </button>
                      ) : null}
                      {agent.status === "disabled" ? (
                        <button
                          type="button"
                          className="border border-line px-3 py-1 text-sm"
                          onClick={() => void changeStatus(agent, "activate")}
                        >
                          Activate
                        </button>
                      ) : null}
                    </div>
                  ) : (
                    <p className="text-sm text-quiet">Protected demonstration agent.</p>
                  )}
                </div>
              </div>
            </RuledCell>
          ))}
        </Ruled>
      ) : null}
    </div>
  );
}
