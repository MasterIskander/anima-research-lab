export type AgentFormValues = {
  display_name: string;
  description: string;
  role_id: string;
  model_profile_id: string;
};

export type AgentFormErrors = Partial<Record<keyof AgentFormValues, string>>;

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function validateAgentForm(values: AgentFormValues): AgentFormErrors {
  const errors: AgentFormErrors = {};
  const name = values.display_name.trim();
  if (name.length === 0) {
    errors.display_name = "Enter a name for this research participant.";
  } else if (name.length > 200) {
    errors.display_name = "The name must be 200 characters or fewer.";
  }
  if (values.description.trim().length > 8000) {
    errors.description = "The description must be 8000 characters or fewer.";
  }
  if (!UUID_PATTERN.test(values.role_id)) {
    errors.role_id = "Choose a research role.";
  }
  if (values.model_profile_id !== "" && !UUID_PATTERN.test(values.model_profile_id)) {
    errors.model_profile_id = "Choose a model profile that belongs to this agent, or leave it empty.";
  }
  return errors;
}

export function agentFormIsValid(errors: AgentFormErrors): boolean {
  return Object.keys(errors).length === 0;
}

export function createAgentPayload(values: AgentFormValues) {
  return {
    display_name: values.display_name.trim(),
    description: values.description.trim() === "" ? null : values.description.trim(),
    role_id: values.role_id,
    model_profile_id: values.model_profile_id === "" ? null : values.model_profile_id,
  };
}
