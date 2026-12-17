export type ApiStatus = "operational" | "unavailable";

export type DatabaseStatus = "connected" | "unavailable" | "not_observed";

export type LaboratoryStatus = {
  api: ApiStatus;
  database: DatabaseStatus;
  application: string | null;
  environment: string | null;
};
